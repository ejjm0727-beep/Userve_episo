"""AI 연결 4단계: 우리 쪽에서 지우면 AI 서버 쪽도 지운다 (원본 ⑧ / 녹음·결과 모두 ⑨), 사진 회수.

AI 서버가 꺼져 있거나 처리 중(409)이면 표시를 남겨 두고 정리 작업(sweep)이 다시 시도한다.
"""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.ai.client import AiError, AiUnavailable
from app.main import create_app
from app.mock.store import DELETED_NAME, MockStore
from tests.test_ai_analysis import SOYEON, make_runner, me, store, uploaded  # noqa: F401
from tests.test_ai_webtoon import WebtoonAi, ready_for_webtoon


class CleanupAi(WebtoonAi):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.audio_deleted, self.recording_deleted = [], []
        self.busy = False                             # True 면 처리 중이라 409

    def delete_audio(self, rid):
        if self.down:
            raise AiUnavailable("down")
        if self.busy:
            raise AiError(409, "processing")
        self.audio_deleted.append(rid)

    def delete_recording(self, rid):
        if self.down:
            raise AiUnavailable("down")
        if self.busy:
            raise AiError(409, "processing")
        self.recording_deleted.append(rid)
        self.deleted.append(rid)


def setup(store, me):
    ai = CleanupAi()
    sid, cand = ready_for_webtoon(store, me, ai)
    make_runner(store, ai).sync_speakers(sid)
    return ai, sid, cand


# ---------------------------------------------------------------- 원본 삭제 요청 → ⑧
def test_delete_recording_deletes_ai_audio_only(store, me):
    ai, sid, cand = setup(store, me)
    store.delete_recording(SOYEON, sid)               # 참여자 누구나
    assert store.ai_cleanup_session_ids() == [sid]
    make_runner(store, ai).sweep()
    assert ai.audio_deleted == ["rec0test0001"] and ai.recording_deleted == []
    assert store.ai_cleanup_session_ids() == []
    # 결과는 남아서 웹툰은 계속 만들 수 있다 (AI v0.5.3: 원본이 지워져도 웹툰 가능)
    assert store.create_episode(me, sid, cand["id"], "3d-anime")["status"] == "generating"


def test_retention_purge_deletes_ai_audio(store, me):
    ai, sid, _ = setup(store, me)
    assert store.purge_expired_recordings(datetime.now(timezone.utc) + timedelta(days=8)) == 1
    make_runner(store, ai).sweep()
    assert ai.audio_deleted == ["rec0test0001"]


# ---------------------------------------------------------------- 세션 폐기 → ⑨
def test_discard_deletes_everything_on_ai(store, me):
    ai, sid, _ = setup(store, me)
    store.discard_session(me, sid)
    make_runner(store, ai).sweep()
    assert ai.recording_deleted == ["rec0test0001"]
    assert store.ai_cleanup_job(sid) is None
    assert store.ai_speaker_job(sid) is None          # AI 쪽에 더는 아무것도 없으니 보낼 것도 없음


def test_all_wins_over_audio(store, me):
    ai, sid, _ = setup(store, me)
    store.delete_recording(me, sid)                   # 원본만
    store.discard_session(me, sid)                    # 그다음 폐기 → 전부
    make_runner(store, ai).sweep()
    assert ai.recording_deleted == ["rec0test0001"] and ai.audio_deleted == []


# ---------------------------------------------------------------- 다시 시도
def test_ai_busy_or_down_retries_later(store, me):
    ai, sid, _ = setup(store, me)
    store.discard_session(me, sid)
    ai.busy = True
    make_runner(store, ai).sweep()
    assert store.ai_cleanup_session_ids() == [sid]    # 처리 중(409) → 남겨 둠
    ai.busy, ai.down = False, True
    make_runner(store, ai).sweep()
    assert store.ai_cleanup_session_ids() == [sid]    # 꺼짐 → 남겨 둠
    ai.down = False
    make_runner(store, ai).sweep()
    assert store.ai_cleanup_session_ids() == [] and ai.recording_deleted == ["rec0test0001"]


def test_nothing_to_do_without_ai(store, me):
    sid = uploaded(store, me)
    store.analyze(me, sid)                            # AI_MODE=mock 으로 분석 (AI 쪽 녹음 없음)
    store.discard_session(me, sid)
    assert store.ai_cleanup_session_ids() == []


# ---------------------------------------------------------------- 사진 회수 · 탈퇴
def test_photo_withdraw_resends_without_photo(store, me):
    store.put_agreements(me, "2026-12", {"photo_ai": True})
    store.put_photo(me, "image/png", b"\x89PNG-me")
    ai, sid, _ = setup(store, me)
    mine = [c for c in ai.speaker_calls if c[2] == "정하은"]
    assert mine[-1][3] is not None                   # 처음엔 사진과 함께

    store.put_agreements(me, "2026-12", {"photo_ai": False})   # 사진 AI 참고 동의 철회 → 사진 삭제
    assert sid in store.ai_resync_session_ids()
    make_runner(store, ai).sweep()
    mine = [c for c in ai.speaker_calls if c[2] == "정하은"]
    assert mine[-1][3] is None                       # 사진 없이 다시 보내 AI 쪽 사진도 지움
    assert store.ai_resync_session_ids() == []


def test_new_photo_is_sent_again(store, me):
    store.put_agreements(me, "2026-12", {"photo_ai": True})
    store.put_photo(me, "image/png", b"\x89PNG-old")
    ai, sid, _ = setup(store, me)
    store.put_photo(me, "image/png", b"\x89PNG-new")
    make_runner(store, ai).sweep()
    assert [c for c in ai.speaker_calls if c[2] == "정하은"][-1][3][1] == b"\x89PNG-new"


def test_first_photo_after_linking_is_sent(store, me):
    ai, sid, _ = setup(store, me)                     # 사진 없이 연결됨
    store.put_agreements(me, "2026-12", {"photo_ai": True})
    store.put_photo(me, "image/png", b"\x89PNG-first")
    make_runner(store, ai).sweep()
    assert [c for c in ai.speaker_calls if c[2] == "정하은"][-1][3][1] == b"\x89PNG-first"


def test_delete_account(store, me):
    store.put_agreements(me, "2026-12", {"photo_ai": True})
    store.put_photo(me, "image/png", b"\x89PNG-me")
    ai, sid, _ = setup(store, me)
    store.delete_me(me)
    make_runner(store, ai).sweep()
    assert ai.audio_deleted == ["rec0test0001"]       # 내가 참여한 녹음 원본
    resent = [c for c in ai.speaker_calls if c[1] == 1][-1]
    assert resent[2] == DELETED_NAME and resent[3] is None    # 이름·사진 회수


# ---------------------------------------------------------------- HTTP: 요청 직후 바로 정리
def test_http_delete_triggers_sweep(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    st, ai = MockStore(), CleanupAi()
    runner = make_runner(st, ai)
    runner.submit, runner.submit_speakers, runner.submit_webtoon = runner.run, runner.sync_speakers, runner.run_webtoon
    runner.submit_sweep = runner.sweep
    c = TestClient(create_app(st, ai=ai, runner=runner))
    tok = c.post("/v1/auth/device", json={"device_id": "ai-cleanup-dev-01"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    me_id = c.get("/v1/me", headers=h).json()["id"]
    sid = uploaded(st, me_id)
    c.post(f"/v1/sessions/{sid}/analyze", headers=h)
    assert c.delete(f"/v1/sessions/{sid}/recording", headers=h).status_code == 200
    assert ai.audio_deleted == ["rec0test0001"]       # 30초를 기다리지 않고 바로
