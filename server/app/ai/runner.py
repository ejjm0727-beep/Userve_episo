"""분석을 뒤에서 진행한다: 녹음 올리기 → 몇 초마다 상태 확인 → 화자·장면 후보 저장.

AI 분석은 10분 녹음에 1~2분 걸려서, `POST /v1/sessions/{id}/analyze` 는 바로 analyzing 을 돌려주고
여기서 이어 간다. 앱은 `GET /v1/sessions/{id}` 로 analyzed / failed 를 기다린다.

- 서버를 다시 켜면 analyzing 인 세션을 이어서 확인한다 (resume).
- 분석 중에 세션이 폐기되면, AI 쪽 처리가 끝나기를 기다렸다가 AI 쪽 녹음도 지운다.
- 작업 큐(1안: Celery)가 붙으면 이 클래스를 그쪽 작업으로 옮긴다.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.ai.client import AiError, AiUnavailable
from app.ai.mapping import AiFormatError, map_analysis, map_webtoon
from app.ai.webtoon import copy_images
from app.core.files import image_type_for

log = logging.getLogger("episo.ai")

MSG_UNAVAILABLE = "AI 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요."
MSG_TIMEOUT = "분석이 너무 오래 걸려 멈췄어요. 다시 시도해 주세요."
MSG_FAILED = "분석에 실패했어요. 다시 시도해 주세요."
MSG_NO_AUDIO = "녹음 원본이 없어 분석할 수 없어요."
MSG_WEBTOON_FAILED = "웹툰을 그리지 못했어요. 다시 시도해 주세요."
MSG_WEBTOON_TIMEOUT = "웹툰이 너무 오래 걸려 멈췄어요. 다시 시도해 주세요."


class AnalysisRunner:
    def __init__(self, store, ai, *, poll_sec: float = 2.0, timeout_sec: float = 20 * 60,
                 max_errors: int = 5, sleep=time.sleep, clock=time.monotonic, workers: int = 4) -> None:
        self.store, self.ai = store, ai
        self.poll_sec, self.timeout_sec, self.max_errors = poll_sec, timeout_sec, max_errors
        self._sleep, self._clock = sleep, clock
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ai-analysis")
        self._active: set[str] = set()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ 바깥에서 부르는 것
    def submit(self, sid: str) -> None:
        """뒤에서 분석을 진행한다. 같은 세션을 두 번 넣어도 한 번만 돈다."""
        self._start(("analyze", sid), self.run, sid)

    def submit_webtoon(self, eid: str) -> None:
        """웹툰 그리기를 뒤에서 진행한다 (화자 연결 다시 보내기 → 그리기 요청 → 상태 확인 → 그림 복사)."""
        self._start(("webtoon", eid), self.run_webtoon, eid)

    def submit_sweep(self) -> None:
        """AI 쪽 지우기·사진 회수를 뒤에서 한 번 돌린다 (지우기 요청 직후 바로 반영되게)."""
        self._start(("sweep", ""), lambda _: self.sweep(), "")

    def submit_speakers(self, sid: str) -> None:
        """화자 연결(이름·사진)을 뒤에서 AI 서버에 보낸다."""
        self._start(("speakers", sid), self.sync_speakers, sid)

    def _start(self, key: tuple[str, str], fn, sid: str) -> None:
        with self._lock:
            if key in self._active:
                return
            self._active.add(key)
        self._pool.submit(self._guarded, key, fn, sid)

    def resume(self) -> int:
        """서버를 켤 때: analyzing 으로 남아 있는 세션을 다시 확인한다."""
        ids = self.store.analyzing_session_ids()
        for sid in ids:
            self.submit(sid)
        eids = self.store.generating_episode_ids()
        for eid in eids:
            self.submit_webtoon(eid)
        return len(ids) + len(eids)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------------ 진행
    def _guarded(self, key: tuple[str, str], fn, sid: str) -> None:
        try:
            fn(sid)
        except Exception:   # 뒤에서 도는 작업이 죽어서 세션이 analyzing 에 멈추지 않게
            log.exception("AI 작업 오류 (%s, 세션 %s)", key[0], sid)
            if key[0] == "analyze":
                self._fail(sid, None, MSG_FAILED)
            elif key[0] == "webtoon":
                self.store.fail_webtoon(sid, MSG_WEBTOON_FAILED)
        finally:
            with self._lock:
                self._active.discard(key)

    # ------------------------------------------------------------------ AI 쪽 지우기 · 사진 회수
    def cleanup(self, sid: str) -> bool:
        """원본 삭제(⑧)나 녹음·결과 모두 삭제(⑨)를 AI 서버에 요청한다. 끝났으면 True.
        AI 가 처리 중(409)이거나 꺼져 있으면 False → 다음 정리 때 다시 시도."""
        job = self.store.ai_cleanup_job(sid)
        if job is None:
            return True
        try:
            if job["kind"] == "all":
                self.ai.delete_recording(job["ai_recording_id"])
            else:
                self.ai.delete_audio(job["ai_recording_id"])
        except (AiUnavailable, AiError) as e:
            log.info("AI 쪽 지우기 다음에 다시 (세션 %s, %s): %s", sid, job["kind"], e)
            return False
        self.store.finish_ai_cleanup(sid, job["kind"])
        return True

    def sweep(self) -> int:
        """지울 것과 사진을 회수할 것을 모두 처리한다. 서버가 주기적으로(AI_SWEEP_INTERVAL_SEC) 부른다."""
        done = 0
        for sid in self.store.ai_cleanup_session_ids():
            done += self.cleanup(sid)
        for sid in self.store.ai_resync_session_ids():
            done += self.sync_speakers(sid)
        return done

    # ------------------------------------------------------------------ 웹툰
    def run_webtoon(self, eid: str, timeout_sec: float = 10 * 60) -> None:
        job = self.store.ai_webtoon_job(eid)
        if job is None:
            return
        # AI 는 장면에 나오는 화자가 모두 연결돼 있어야 그린다. 못 보낸 연결이 있으면 지금 보낸다.
        if not self.sync_speakers(job["session_id"]):
            self.store.fail_webtoon(eid, MSG_UNAVAILABLE)
            return
        rid, rank = job["ai_recording_id"], job["rank"]
        try:
            self.ai.start_webtoon(rid, rank, job["style_key"])
        except AiUnavailable:
            self.store.fail_webtoon(eid, MSG_UNAVAILABLE)
            return
        except AiError as e:
            log.warning("AI 가 웹툰 요청을 거절 (회차 %s): %s", eid, e)
            self.store.fail_webtoon(eid, MSG_WEBTOON_FAILED)
            return
        deadline, errors = self._clock() + timeout_sec, 0
        while True:
            self._sleep(self.poll_sec)
            if self.store.ai_webtoon_job(eid) is None:     # 기다리는 사이 회차가 지워짐
                return
            try:
                resp = self.ai.get_webtoon(rid, rank)
                errors = 0
            except AiUnavailable:
                errors += 1
                if errors >= self.max_errors:
                    self.store.fail_webtoon(eid, MSG_UNAVAILABLE)
                    return
                continue
            except AiError as e:
                log.warning("AI 웹툰 상태 확인 거절 (회차 %s): %s", eid, e)
                self.store.fail_webtoon(eid, MSG_WEBTOON_FAILED)
                return
            status = resp.get("status")
            if status == "done":
                self._finish_webtoon(eid, resp)
                return
            if status == "failed":
                log.warning("AI 웹툰 실패 (회차 %s): %s", eid, resp.get("error"))
                self.store.fail_webtoon(eid, MSG_WEBTOON_FAILED)
                return
            if self._clock() >= deadline:
                self.store.fail_webtoon(eid, MSG_WEBTOON_TIMEOUT)
                return

    def _finish_webtoon(self, eid: str, resp: dict) -> None:
        try:
            result = map_webtoon(resp)
            keys = copy_images(self.ai, self.store.files, eid, result)
        except AiUnavailable:
            self.store.fail_webtoon(eid, MSG_UNAVAILABLE)
            return
        except (AiError, AiFormatError, KeyError, TypeError, ValueError) as e:
            log.warning("AI 웹툰 결과 처리 실패 (회차 %s): %s", eid, e)
            self.store.fail_webtoon(eid, MSG_WEBTOON_FAILED)
            return
        old = self.store.complete_webtoon(eid, result, keys)
        stale = old if old is not None else [keys["full"], *keys["panels"].values()]   # 늦었으면 새 파일을 지움
        for key in stale:
            self.store.files.delete(key)

    # ------------------------------------------------------------------ 화자 연결
    def sync_speakers(self, sid: str, rounds: int = 3) -> bool:
        """아직 안 보낸 화자 연결을 AI 서버에 보낸다. 전부 보냈으면 True.
        보내는 사이 연결이 바뀌면 다음 바퀴에 다시 보낸다. AI 서버가 꺼져 있으면 False (웹툰 만들 때 다시 시도)."""
        for _ in range(rounds):
            job = self.store.ai_speaker_job(sid)
            if job is None:
                return self.store.speakers_synced(sid)
            for sp in job["speakers"]:
                photo = None
                if sp["photo_key"]:
                    data = self.store.files.get(sp["photo_key"])
                    if data is not None:
                        key = sp["photo_key"]
                        photo = ("photo" + key[key.rfind("."):], data, image_type_for(key))
                try:
                    self.ai.set_speaker(job["ai_recording_id"], sp["ai_index"], sp["name"], photo)
                except (AiUnavailable, AiError) as e:
                    log.warning("화자 연결 전송 실패 (세션 %s, 화자 %s): %s", sid, sp["label"], e)
                    return False
                self.store.mark_speaker_synced(sid, sp["label"], sp["user_id"])
        return self.store.ai_speaker_job(sid) is None and self.store.speakers_synced(sid)

    def run(self, sid: str) -> None:
        """한 세션의 분석을 끝까지 진행한다 (테스트에서는 바로 부른다)."""
        job = self.store.ai_job(sid)
        if job is None:
            return
        rid = job["ai_recording_id"] or self._upload(sid, job)
        if rid is None:
            return
        self._poll(sid, rid)

    def _upload(self, sid: str, job: dict) -> str | None:
        data = self.store.files.get(job["storage_key"])
        if data is None:
            self._fail(sid, None, MSG_NO_AUDIO)
            return None
        try:
            rid = self.ai.upload_recording(data, job["filename"], job["content_type"],
                                           job["num_speakers"], job["title"])
        except AiUnavailable as e:
            log.warning("AI 업로드 실패 (세션 %s): %s", sid, e)
            self._fail(sid, None, MSG_UNAVAILABLE)
            return None
        except AiError as e:
            log.warning("AI 가 녹음을 거절 (세션 %s): %s", sid, e)
            self._fail(sid, None, MSG_FAILED)
            return None
        if not self.store.set_ai_recording_id(sid, rid):
            self._cleanup(rid)   # 올리는 사이 세션이 폐기됨
            return None
        return rid

    def _poll(self, sid: str, rid: str) -> None:
        deadline = self._clock() + self.timeout_sec
        errors = 0
        while True:
            try:
                resp = self.ai.get_recording(rid)
                errors = 0
            except AiUnavailable as e:
                errors += 1
                log.warning("AI 상태 확인 실패 %d/%d (세션 %s): %s", errors, self.max_errors, sid, e)
                if errors >= self.max_errors:
                    self._fail(sid, rid, MSG_UNAVAILABLE)
                    return
                self._sleep(self.poll_sec)
                continue
            except AiError as e:   # 예: AI 쪽에서 녹음이 지워짐(404)
                log.warning("AI 상태 확인 거절 (세션 %s): %s", sid, e)
                self._fail(sid, rid, MSG_FAILED)
                return

            status = resp.get("status")
            if self.store.ai_job(sid) is None:          # 분석 중에 세션이 폐기됨
                if status != "processing":
                    self._cleanup(rid)
                    return
            elif status == "done":
                try:
                    result = map_analysis(resp)
                except (AiFormatError, KeyError, TypeError, ValueError) as e:
                    log.warning("AI 응답 형식 오류 (세션 %s): %s", sid, e)
                    self._fail(sid, rid, MSG_FAILED)
                    return
                if not self.store.complete_analysis(sid, result):
                    self._cleanup(rid)
                return
            elif status == "failed":
                log.warning("AI 분석 실패 (세션 %s): %s", sid, resp.get("error"))
                self._fail(sid, rid, MSG_FAILED)
                return

            if self._clock() >= deadline:
                self._fail(sid, rid, MSG_TIMEOUT)
                return
            self._sleep(self.poll_sec)

    # ------------------------------------------------------------------ 정리
    def _fail(self, sid: str, rid: str | None, message: str) -> None:
        self.store.fail_analysis(sid, message)
        if rid:
            self._cleanup(rid)   # 다시 시도하면 새로 올리므로, 실패한 AI 쪽 녹음은 지운다

    def _cleanup(self, rid: str) -> None:
        try:
            self.ai.delete_recording(rid)
        except (AiError, AiUnavailable) as e:   # 처리 중(409)이거나 꺼져 있으면 AI 쪽 7일 자동 삭제에 맡긴다
            log.warning("AI 쪽 녹음 %s 삭제 실패: %s", rid, e)
