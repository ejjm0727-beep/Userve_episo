"""AI 분석 연결 테스트. 실제 AI 서버 없이 가짜 AI 와 httpx 가짜 전송으로 확인한다.

응답 모양은 AI 담당 API.md v0.5 (tests/fixtures/ai_analysis_done.json 은 그 모양으로 만든 예시).
"""

import copy
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai import runner as runner_mod
from app.ai.client import AiError, AiUnavailable, HttpAiClient
from app.ai.mapping import AiFormatError, map_analysis, to_label, to_ms
from app.ai.runner import AnalysisRunner
from app.core.files import LocalFileStorage
from app.main import create_app
from app.mock import seed
from app.mock.store import MockStore

DONE = json.loads((Path(__file__).parent / "fixtures" / "ai_analysis_done.json").read_text(encoding="utf-8"))
MANGWON = seed.demo_id("group:mangwon")
SOYEON = seed.demo_id("user:soyeon")
AUDIO = b"fake-m4a-" * 50


class FakeAi:
    """AI 서버 흉내. get_recording 이 돌려줄 응답을 차례로 정해 둔다."""

    def __init__(self, responses=None, upload_error=None):
        self.responses = list(responses or [{"status": "processing", "stage": "speakers"}, DONE])
        self.upload_error = upload_error
        self.uploads, self.deleted, self.samples = [], [], []

    def upload_recording(self, data, filename, content_type, num_speakers, title=""):
        if self.upload_error:
            raise self.upload_error
        self.uploads.append({"size": len(data), "filename": filename, "content_type": content_type,
                             "num_speakers": num_speakers, "title": title})
        return "rec0test0001"

    def get_recording(self, rid):
        r = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(r, Exception):
            raise r
        return r

    def speaker_sample(self, rid, index):
        self.samples.append((rid, index))
        return b"RIFF-fake-wav"

    def delete_recording(self, rid):
        self.deleted.append(rid)


@pytest.fixture(params=["mock", "db"])
def store(request, tmp_path):
    disk = LocalFileStorage(tmp_path / "files")
    if request.param == "mock":
        st = MockStore(file_storage=disk)
    else:
        from sqlalchemy import create_engine

        from app.db.store import SqlStore
        st = SqlStore(create_engine(f"sqlite:///{tmp_path / 'ai.db'}"), secret_key="test-secret",
                      seed_demo=True, create_tables=True, file_storage=disk)
    return st


@pytest.fixture
def me(store):
    uid = store.auth_device("ai-me-device-0001")["user_id"]
    store.put_profile(uid, "정하은")
    return uid


def uploaded(store, me) -> str:
    sid = store.create_session(me, MANGWON, [SOYEON], creator_consent=True)["id"]
    store.consent(SOYEON, sid, True)
    store.set_duration(me, sid, 600)
    store.start_recording(me, sid)
    store.upload_recording(me, sid, "audio/mp4", AUDIO, 300_000)
    return sid


def make_runner(store, ai, **kw):
    t = {"now": 0.0}

    def sleep(sec):
        t["now"] += sec
    return AnalysisRunner(store, ai, sleep=sleep, clock=lambda: t["now"], **kw)


# ---------------------------------------------------------------- 응답 변환
def test_time_and_label():
    assert to_ms("03:18") == 198_000 and to_ms("1:02:05") == 3_725_000 and to_ms("00:00") == 0
    assert to_label("화자 A") == "A" and to_label("화자 d") == "D"
    for bad in ("3분", "", "03:7"):
        with pytest.raises(AiFormatError):
            to_ms(bad)
    with pytest.raises(AiFormatError):
        to_label("화자 E")


def test_map_analysis():
    r = map_analysis(DONE)
    assert r["model"] == "gemini-3.8-flash"
    assert r["speakers"] == [{"label": "A", "ai_index": 1, "sample_text": "비 온다, 우산 있는 사람?"},
                             {"label": "B", "ai_index": 2, "sample_text": "내 우산에 다 들어와!"}]
    first = r["candidates"][0]                       # rank 순으로 정렬
    assert first["rank"] == 1 and first["start_ms"] == 198_000 and first["end_ms"] == 242_000
    assert first["quote"] == "“분명 셋이 들어갈 수 있다며?”\n“마음만은 가능했지.”"   # 앞 2개만
    assert first["rationale"] == "웃음과 박수가 함께 터져서 추천했어요."
    assert first["observed_features"] == ["웃음", "박수", "감탄사"]
    assert "voice" not in r["speakers"][0]           # 목소리 묘사는 저장하지 않음


def test_map_analysis_rejects_five_speakers():
    bad = copy.deepcopy(DONE)
    bad["speakers"].append({"index": 5, "label": "화자 E", "sample_text": ""})
    with pytest.raises(AiFormatError):
        map_analysis(bad)


# ---------------------------------------------------------------- 분석 진행 (두 저장소)
def test_analyze_with_ai(store, me):
    ai = FakeAi()
    store.ai = ai
    sid = uploaded(store, me)
    started = store.analyze(me, sid)
    assert started["status"] == "analyzing" and started["analysis_error"] is None
    make_runner(store, ai).run(sid)

    s = store.get_session(me, sid)
    assert s["status"] == "analyzed" and s["recording"]["delete_after"]
    assert ai.uploads == [{"size": len(AUDIO), "filename": "recording.m4a", "content_type": "audio/mp4",
                           "num_speakers": 2, "title": "망원동 삼총사"}]
    assert [sp["label"] for sp in store.get_speakers(me, sid)] == ["A", "B"]
    cands = store.get_candidates(me, sid)
    assert [c["title"] for c in cands] == ["비 오는 날의 우산 작전", "지름길의 비밀"]
    assert cands[0]["observed_features"] == ["웃음", "박수", "감탄사"]
    assert cands[0]["rationale_kind"] == "estimate"
    assert store.speaker_sample(SOYEON, sid, "B") == b"RIFF-fake-wav"
    assert ai.samples == [("rec0test0001", 2)]
    assert ai.deleted == []                          # 웹툰에 쓰므로 AI 쪽 녹음은 남긴다


def test_ai_failure_marks_failed_and_can_retry(store, me):
    ai = FakeAi([{"status": "failed", "error": "audio too short"}])
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai).run(sid)
    s = store.get_session(me, sid)
    assert s["status"] == "failed" and s["analysis_error"] == runner_mod.MSG_FAILED
    assert "audio too short" not in s["analysis_error"]   # AI 내부 오류 문구는 앱에 그대로 보이지 않게
    assert ai.deleted == ["rec0test0001"]            # 실패한 AI 쪽 녹음은 지움

    ai.responses = [DONE]
    assert store.analyze(me, sid)["status"] == "analyzing"   # 다시 시도
    make_runner(store, ai).run(sid)
    assert store.get_session(me, sid)["status"] == "analyzed"
    assert len(ai.uploads) == 2


def test_ai_unreachable(store, me):
    ai = FakeAi([AiUnavailable("down")])
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai, max_errors=3).run(sid)
    assert store.get_session(me, sid)["analysis_error"] == runner_mod.MSG_UNAVAILABLE


def test_upload_rejected(store, me):
    ai = FakeAi(upload_error=AiError(400, "bad file"))
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai).run(sid)
    assert store.get_session(me, sid)["status"] == "failed"


def test_timeout(store, me):
    ai = FakeAi([{"status": "processing", "stage": "scenes"}])
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai, poll_sec=60, timeout_sec=300).run(sid)
    assert store.get_session(me, sid)["analysis_error"] == runner_mod.MSG_TIMEOUT


def test_discard_during_analysis_deletes_ai_copy(store, me):
    ai = FakeAi([{"status": "processing"}, {"status": "processing"}, DONE])
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    runner = make_runner(store, ai)
    job = store.ai_job(sid)
    rid = runner._upload(sid, job)
    store.discard_session(me, sid)                   # 분석 중에 '다시 녹음'
    runner._poll(sid, rid)
    assert store.get_session(me, sid)["status"] == "discarded"
    assert ai.deleted == ["rec0test0001"]            # AI 처리가 끝난 뒤 AI 쪽도 지움


def test_bad_ai_response_fails(store, me):
    bad = copy.deepcopy(DONE)
    bad["scenes"][0]["start"] = "언젠가"
    ai = FakeAi([bad])
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    make_runner(store, ai).run(sid)
    assert store.get_session(me, sid)["status"] == "failed"


def test_resume_after_restart(store, me):
    ai = FakeAi([DONE])
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    store.set_ai_recording_id(sid, "rec0test0001")   # 올린 뒤 서버가 꺼졌다고 치자
    runner = make_runner(store, ai)
    submitted = []
    runner.submit = submitted.append
    assert runner.resume() == 1 and submitted == [sid]
    runner.run(sid)
    assert store.get_session(me, sid)["status"] == "analyzed"
    assert ai.uploads == []                          # 이미 올렸으면 다시 올리지 않음


def test_without_ai_still_instant(store, me):
    sid = uploaded(store, me)
    assert store.analyze(me, sid)["status"] == "analyzed"   # AI_MODE=mock: 예시 결과 바로
    assert store.get_candidates(me, sid)[0]["observed_features"] == []


# ---------------------------------------------------------------- HTTP 클라이언트 (가짜 전송)
def test_http_client_requests_and_errors():
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.path == "/recordings" and req.method == "POST":
            return httpx.Response(202, json={"id": "abc123", "status": "processing"})
        if req.url.path == "/recordings/abc123":
            return httpx.Response(200, json=DONE) if req.method == "GET" else httpx.Response(404, json={})
        if req.url.path.endswith("/sample.wav"):
            return httpx.Response(410, json={"detail": "deleted"})
        if req.url.path == "/recordings/boom":
            return httpx.Response(503, text="tunnel down")
        return httpx.Response(401, json={"detail": "팀 키가 틀렸어요"})

    c = HttpAiClient("https://ai.example", "team-key-123", transport=httpx.MockTransport(handler))
    assert c.upload_recording(b"abc", "recording.m4a", "audio/mp4", 3, "모임") == "abc123"
    up = seen[0]
    assert up.headers["X-Team-Key"] == "team-key-123"
    assert b'name="num_speakers"' in up.content and b"recording.m4a" in up.content
    assert c.get_recording("abc123")["status"] == "done"
    assert c.speaker_sample("abc123", 1) is None      # 원본 삭제됨(410)
    c.delete_recording("abc123")                      # 404 = 이미 없음 → 오류 아님
    with pytest.raises(AiUnavailable):
        c.get_recording("boom")
    with pytest.raises(AiError) as e:
        c.get_recording("other")
    assert e.value.status == 401


def test_http_client_unreachable():
    def handler(req):
        raise httpx.ConnectError("no route")
    c = HttpAiClient("https://ai.example", "k", transport=httpx.MockTransport(handler))
    with pytest.raises(AiUnavailable):
        c.get_recording("x")
    with pytest.raises(ValueError):
        HttpAiClient("https://ai.example", "")


# ---------------------------------------------------------------- API 전체 흐름
def test_http_analyze_flow(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    store, ai = MockStore(), FakeAi()
    runner = make_runner(store, ai)
    runner.submit = runner.run                       # 테스트에서는 뒤에서 돌리지 않고 바로
    runner.submit_sweep = runner.sweep
    c = TestClient(create_app(store, ai=ai, runner=runner))

    def login(device):
        tok = c.post("/v1/auth/device", json={"device_id": device}).json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}
    me = login("ai-http-device-01")
    sid = c.post(f"/v1/groups/{MANGWON}/sessions", json={"participant_ids": [SOYEON], "creator_consent": True},
                 headers=me).json()["id"]
    store.consent(SOYEON, sid, True)
    c.patch(f"/v1/sessions/{sid}", json={"duration_limit_sec": 600}, headers=me)
    c.post(f"/v1/sessions/{sid}/start", headers=me)
    c.put(f"/v1/sessions/{sid}/recording", files={"file": ("r.m4a", AUDIO, "audio/mp4")}, headers=me)

    res = c.post(f"/v1/sessions/{sid}/analyze", headers=me)
    assert res.status_code == 202
    s = c.get(f"/v1/sessions/{sid}", headers=me).json()
    assert s["status"] == "analyzed" and s["analysis_error"] is None
    cands = c.get(f"/v1/sessions/{sid}/candidates", headers=me).json()["items"]
    assert cands[0]["observed_features"] == ["웃음", "박수", "감탄사"]
    sample = c.get(f"/v1/sessions/{sid}/speakers/A/sample", headers=me)
    assert sample.status_code == 200 and sample.content == b"RIFF-fake-wav"


def test_background_thread(store, me):
    """실제로 뒤(스레드)에서 돌려도 끝까지 가는지."""
    ai = FakeAi()
    store.ai = ai
    sid = uploaded(store, me)
    store.analyze(me, sid)
    runner = AnalysisRunner(store, ai, poll_sec=0.01)
    runner.submit(sid)
    runner.submit(sid)                               # 두 번 넣어도 한 번만
    runner._pool.shutdown(wait=True)
    assert store.get_session(me, sid)["status"] == "analyzed"
    assert len(ai.uploads) == 1
