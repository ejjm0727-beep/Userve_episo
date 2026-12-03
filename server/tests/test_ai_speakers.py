"""AI 연결 2단계: 화자 연결(이름·사진)을 AI 서버에 보내기. 가짜 AI 로 확인한다."""

from urllib.parse import parse_qs

import httpx
from fastapi.testclient import TestClient

from app.ai.client import AiUnavailable, HttpAiClient
from app.main import create_app
from app.mock.store import MockStore
from tests.test_ai_analysis import DONE, MANGWON, SOYEON, FakeAi, make_runner, me, store, uploaded  # noqa: F401

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class SpeakerAi(FakeAi):
    def __init__(self, *a, fail_times=0, **kw):
        super().__init__(*a, **kw)
        self.speaker_calls, self.fail_times = [], fail_times

    def set_speaker(self, rid, index, name, photo=None):
        if self.fail_times:
            self.fail_times -= 1
            raise AiUnavailable("down")
        self.speaker_calls.append((rid, index, name, photo))
        return {"index": index, "name": name, "has_photo": photo is not None}


def analyzed(store, me, ai) -> str:
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai).run(sid)
    assert store.get_session(me, sid)["status"] == "analyzed"
    return sid


def test_sync_names_and_consented_photo(store, me):
    ai = SpeakerAi()
    store.put_agreements(me, "2026-12", {"photo_ai": True})
    store.put_photo(me, "image/png", PNG)
    sid = analyzed(store, me, ai)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    assert store.speakers_synced(sid) is False

    assert make_runner(store, ai).sync_speakers(sid) is True
    calls = {c[1]: c for c in ai.speaker_calls}
    assert calls[1][:3] == ("rec0test0001", 1, "정하은")
    assert calls[1][3][1] == PNG and calls[1][3][2] == "image/png"      # 동의한 내 사진
    assert calls[2][:3] == ("rec0test0001", 2, "박소연") and calls[2][3] is None   # 사진 없음
    assert store.speakers_synced(sid) is True

    make_runner(store, ai).sync_speakers(sid)
    assert len(ai.speaker_calls) == 2                # 이미 보낸 건 다시 보내지 않음


def test_reassign_resends(store, me):
    ai = SpeakerAi()
    sid = analyzed(store, me, ai)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    make_runner(store, ai).sync_speakers(sid)
    store.assign_speakers(me, sid, {"A": SOYEON, "B": me})          # 잘못 연결해서 바꿈
    assert store.speakers_synced(sid) is False
    make_runner(store, ai).sync_speakers(sid)
    assert [(c[1], c[2]) for c in ai.speaker_calls[2:]] == [(1, "박소연"), (2, "정하은")]


def test_same_assignment_not_resent(store, me):
    ai = SpeakerAi()
    sid = analyzed(store, me, ai)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    make_runner(store, ai).sync_speakers(sid)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})          # 같은 연결로 다시 저장
    assert store.speakers_synced(sid) is True


def test_ai_down_then_retry(store, me):
    ai = SpeakerAi(fail_times=1)
    sid = analyzed(store, me, ai)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    assert make_runner(store, ai).sync_speakers(sid) is False
    assert store.speakers_synced(sid) is False
    assert make_runner(store, ai).sync_speakers(sid) is True        # 다음에 다시 보내면 됨


def test_changed_while_sending_is_not_marked(store, me):
    ai = SpeakerAi()
    sid = analyzed(store, me, ai)
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    assert store.mark_speaker_synced(sid, "A", SOYEON) is False     # 보낸 사람과 지금 연결이 다름
    assert store.mark_speaker_synced(sid, "A", me) is True


def test_no_job_without_ai_analysis(store, me):
    sid = uploaded(store, me)
    store.analyze(me, sid)                           # AI 없이 예시 결과
    store.assign_speakers(me, sid, {"A": me, "B": SOYEON})
    assert store.ai_speaker_job(sid) is None         # AI 쪽 녹음이 없으니 보낼 것도 없음


def test_http_assign_triggers_sync(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    st, ai = MockStore(), SpeakerAi()
    runner = make_runner(st, ai)
    runner.submit = runner.run
    runner.submit_speakers = runner.sync_speakers
    runner.submit_sweep = runner.sweep
    c = TestClient(create_app(st, ai=ai, runner=runner))
    tok = c.post("/v1/auth/device", json={"device_id": "ai-spk-device-01"}).json()["access_token"]
    me_h = {"Authorization": f"Bearer {tok}"}
    me_id = c.get("/v1/me", headers=me_h).json()["id"]
    sid = uploaded(st, me_id)
    c.post(f"/v1/sessions/{sid}/analyze", headers=me_h)
    res = c.put(f"/v1/sessions/{sid}/speakers", json={"assignments": {"A": me_id, "B": SOYEON}}, headers=me_h)
    assert res.status_code == 200
    assert len(ai.speaker_calls) == 2 and st.speakers_synced(sid)


def test_http_client_set_speaker():
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json={"index": 1, "label": "화자 A", "name": "민지", "has_photo": True})

    c = HttpAiClient("https://ai.example", "k", transport=httpx.MockTransport(handler))
    assert c.set_speaker("abc", 1, "민지", ("photo.png", PNG, "image/png"))["has_photo"] is True
    req = seen[0]
    assert req.url.path == "/recordings/abc/speakers/1" and req.method == "POST"
    assert b'name="name"' in req.content and "민지".encode() in req.content and b"photo.png" in req.content
    c.set_speaker("abc", 2, "가" * 30)                 # 사진이 없으면 일반 폼으로 감 (AI 서버 Form 이 둘 다 받음)
    assert parse_qs(seen[1].content.decode())["name"] == ["가" * 20]     # 20자로 자름
