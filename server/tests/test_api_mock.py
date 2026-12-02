"""목업 API를 HTTP로 끝까지 호출해 보는 테스트 (FastAPI TestClient).

프로필 → 모임 → 녹음 세션 → 동의 → 녹음 → 분석 → 목소리 연결 → 장면 → 4컷 → 저장 → 아카이브
"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.mock import seed

MANGWON = seed.demo_id("group:mangwon")
SOYEON = seed.demo_id("user:soyeon")
MINJI = seed.demo_id("user:minji")


@pytest.fixture(params=["mock", "db"])
def client(request, monkeypatch, tmp_path):
    """같은 HTTP 흐름을 메모리 목업과 DB 저장소(sqlite 파일) 모두로 돌린다."""
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")   # 테스트 중에는 자동 삭제 작업을 돌리지 않는다
    from app.core.config import get_settings
    get_settings.cache_clear()
    store = None
    if request.param == "db":
        from sqlalchemy import create_engine

        from app.db.store import SqlStore
        store = SqlStore(create_engine(f"sqlite:///{tmp_path / 'api.db'}"), secret_key="test-secret",
                         seed_demo=True, create_tables=True)
    return TestClient(create_app(store))


@pytest.fixture
def auth(client):
    res = client.post("/v1/auth/device", json={"device_id": "api-test-device-1"})
    assert res.status_code == 200 and res.json()["is_new"] is True
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_requires_token(client):
    res = client.get("/v1/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_validation_error_format(client, auth):
    res = client.put("/v1/me/profile", json={}, headers=auth)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_profile_and_photo(client, auth):
    assert client.get("/v1/me", headers=auth).json()["profile_completed"] is False
    assert client.put("/v1/me/profile", json={"display_name": "정하은"}, headers=auth).status_code == 200

    no_consent = client.put("/v1/me/photo", files={"file": ("me.png", b"\x89PNG", "image/png")}, headers=auth)
    assert no_consent.status_code == 409
    assert no_consent.json()["error"]["code"] == "PHOTO_AI_CONSENT_REQUIRED"

    client.put("/v1/me/agreements", json={"version": "2026-12", "items": {"photo_ai": True}}, headers=auth)
    ok = client.put("/v1/me/photo", files={"file": ("me.png", b"\x89PNG", "image/png")}, headers=auth)
    assert ok.status_code == 200
    assert client.get("/v1/me", headers=auth).json()["profile_completed"] is True
    assert client.delete("/v1/me/photo", headers=auth).status_code == 204


def test_home_lists_demo_groups(client, auth):
    items = client.get("/v1/groups", headers=auth).json()["items"]
    assert {g["name"] for g in items} == {"망원동 삼총사", "한강 산책부", "점심 원정대"}
    episodes = client.get(f"/v1/groups/{MANGWON}/episodes", headers=auth).json()["items"]
    assert [e["episode_no"] for e in episodes] == [3, 2, 1]


def test_full_flow(client, auth):
    me = client.get("/v1/me", headers=auth).json()["id"]

    s = client.post(f"/v1/groups/{MANGWON}/sessions",
                    json={"participant_ids": [SOYEON, MINJI], "creator_consent": True}, headers=auth)
    assert s.status_code == 201
    sid = s.json()["id"]
    assert client.patch(f"/v1/sessions/{sid}", json={"duration_limit_sec": 300}, headers=auth).status_code == 200

    # 전원 동의 전: 시작 거절
    blocked = client.post(f"/v1/sessions/{sid}/start", headers=auth)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "CONSENT_INCOMPLETE"

    # 데모용: 다른 참여자 동의 시뮬레이션
    sim = client.post(f"/v1/dev/sessions/{sid}/simulate-consents", headers=auth).json()
    assert sim["all_agreed"] is True and sim["status"] == "ready"

    assert client.post(f"/v1/sessions/{sid}/start", headers=auth).json()["status"] == "recording"
    up = client.put(f"/v1/sessions/{sid}/recording", files={"file": ("r.m4a", b"0" * 100, "audio/m4a")},
                    data={"duration_ms": "72000"}, headers=auth)
    assert up.status_code == 200 and up.json()["status"] == "uploaded"
    assert client.post(f"/v1/sessions/{sid}/analyze", headers=auth).status_code == 202

    speakers = client.get(f"/v1/sessions/{sid}/speakers", headers=auth).json()["items"]
    assert [sp["label"] for sp in speakers] == ["A", "B", "C"]
    sample = client.get(f"/v1/sessions/{sid}/speakers/A/sample", headers=auth)
    assert sample.status_code == 200 and sample.headers["content-type"] == "audio/wav"
    assert client.put(f"/v1/sessions/{sid}/speakers",
                      json={"assignments": {"A": MINJI, "B": SOYEON, "C": me}}, headers=auth).status_code == 200

    cands = client.get(f"/v1/sessions/{sid}/candidates", headers=auth).json()["items"]
    assert cands[0]["title"] == "비 오는 날의 우산 작전" and cands[0]["rationale_kind"] == "estimate"

    styles = client.get("/v1/comic-styles", headers=auth).json()["items"]
    ep = client.post(f"/v1/sessions/{sid}/episodes",
                     json={"candidate_id": cands[0]["id"], "style_key": styles[0]["key"]}, headers=auth)
    assert ep.status_code == 202
    eid = ep.json()["id"]
    assert ep.json()["visibility"] == "group"

    edited = client.patch(f"/v1/episodes/{eid}/panels/2", json={"dialogue": "내 우산은 마음이 넓어!"}, headers=auth)
    assert edited.json()["panels"][1]["dialogue"] == "내 우산은 마음이 넓어!"

    saved = client.post(f"/v1/episodes/{eid}/save", headers=auth).json()
    assert saved["status"] == "saved" and saved["episode_no"] == 4

    books = client.get("/v1/archive", params={"q": "망원"}, headers=auth).json()["items"]
    assert books[0]["episode_count"] == 4
    assert client.delete(f"/v1/episodes/{eid}", headers=auth).status_code == 204
    assert client.get(f"/v1/episodes/{eid}", headers=auth).status_code == 404


def test_withdraw_deletes_original(client, auth):
    sid = client.post(f"/v1/groups/{MANGWON}/sessions",
                      json={"participant_ids": [SOYEON], "creator_consent": True}, headers=auth).json()["id"]
    client.post(f"/v1/dev/sessions/{sid}/simulate-consents", headers=auth)
    client.patch(f"/v1/sessions/{sid}", json={"duration_limit_sec": 60}, headers=auth)
    client.post(f"/v1/sessions/{sid}/start", headers=auth)
    client.put(f"/v1/sessions/{sid}/recording", files={"file": ("r.m4a", b"0", "audio/m4a")}, headers=auth)

    res = client.post(f"/v1/sessions/{sid}/consent/withdraw", headers=auth).json()
    assert res["status"] == "discarded" and res["recording"] is None


def test_cannot_leave_group_while_recording_api(client, auth):
    sid = client.post(f"/v1/groups/{MANGWON}/sessions",
                      json={"participant_ids": [SOYEON], "creator_consent": True}, headers=auth).json()["id"]
    client.post(f"/v1/dev/sessions/{sid}/simulate-consents", headers=auth)
    client.patch(f"/v1/sessions/{sid}", json={"duration_limit_sec": 60}, headers=auth)
    client.post(f"/v1/sessions/{sid}/start", headers=auth)
    res = client.delete(f"/v1/groups/{MANGWON}/members/me", headers=auth)
    assert res.status_code == 409
