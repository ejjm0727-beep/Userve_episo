"""QR 초대 코드와 가입 약관 동의 기록 테스트 (메모리·DB 두 저장소 모두)."""

import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.errors import ApiError
from app.main import create_app
from app.mock import seed
from app.mock.store import MockStore


def demo(key: str) -> str:
    return seed.demo_id(f"user:{key}")


@pytest.fixture(params=["mock", "db"])
def store(request, tmp_path):
    if request.param == "mock":
        return MockStore()
    from sqlalchemy import create_engine

    from app.db.store import SqlStore
    return SqlStore(create_engine(f"sqlite:///{tmp_path / 'inv.db'}"), secret_key="test-secret",
                    seed_demo=True, create_tables=True)


@pytest.fixture
def me(store):
    uid = store.auth_device("invite-me-device-01")["user_id"]
    store.put_profile(uid, "정하은")
    return uid


@pytest.fixture
def group(store, me):
    """나(참여) + 소연(초대 중) = 2명인 새 모임."""
    return store.create_group(me, "새 모임", [demo("soyeon")])["id"]


def outsider(store, n: int) -> str:
    uid = store.auth_device(f"outsider-device-{n:04d}")["user_id"]
    store.put_profile(uid, f"외부{n}")
    return uid


# ---------------------------------------------------------------- QR 초대 코드
def test_issue_code(store, me, group):
    inv = store.create_invite_code(me, group)
    assert re.fullmatch(r"[A-HJ-NP-Z2-9]{8}", inv["code"])
    assert inv["join_url"] == f"episo://join?group={group}&code={inv['code']}"


def test_code_expires_in_10_minutes(store, me, group):
    inv = store.create_invite_code(me, group)
    guest = outsider(store, 1)
    real_now = store.clock()
    store.clock = lambda: real_now + timedelta(minutes=9, seconds=50)
    assert store.preview_invite(guest, inv["code"])["group"]["name"] == "새 모임"
    store.clock = lambda: real_now + timedelta(minutes=10, seconds=5)
    with pytest.raises(ApiError) as e:
        store.join_by_invite(guest, inv["code"])
    assert e.value.status == 404


def test_only_members_can_issue(store, me, group):
    guest = outsider(store, 2)
    with pytest.raises(ApiError) as e:
        store.create_invite_code(guest, group)
    assert e.value.status == 403


def test_new_code_revokes_old(store, me, group):
    old = store.create_invite_code(me, group)["code"]
    new = store.create_invite_code(me, group)["code"]
    guest = outsider(store, 3)
    with pytest.raises(ApiError):
        store.join_by_invite(guest, old)
    assert store.join_by_invite(guest, new.lower())["id"] == group   # 소문자로 입력해도 됨


def test_join_by_code_without_friendship(store, me, group):
    code = store.create_invite_code(me, group)["code"]
    guest = outsider(store, 4)
    assert store.preview_invite(guest, code)["already_member"] is False
    detail = store.join_by_invite(guest, code)
    statuses = {mb["display_name"]: mb["status"] for mb in detail["members"]}
    assert statuses["외부4"] == "joined"
    assert store.preview_invite(guest, code)["already_member"] is True
    assert store.join_by_invite(guest, code)["id"] == group           # 두 번 눌러도 그대로


def test_group_max_four(store, me, group):
    code = store.create_invite_code(me, group)["code"]
    store.join_by_invite(outsider(store, 5), code)   # 3명
    store.join_by_invite(outsider(store, 6), code)   # 4명 (나·소연(초대 중)·외부5·외부6)
    with pytest.raises(ApiError) as e:
        store.join_by_invite(outsider(store, 7), code)
    assert e.value.code == "GROUP_FULL"
    # 초대 중이던 소연은 자리가 이미 잡혀 있으니 코드로 들어올 수 있다
    assert store.join_by_invite(demo("soyeon"), code)["id"] == group


def test_create_group_over_four_rejected(store, me):
    req = store.list_friend_requests(me, "incoming")[0]
    store.respond_friend_request(me, req["id"], True)      # 서준도 친구가 됨 → 친구 4명
    friends = [demo(k) for k in ("soyeon", "minji", "jihoon", "seojun")]
    with pytest.raises(ApiError) as e:
        store.create_group(me, "다섯 명", friends)
    assert e.value.status == 400


# ---------------------------------------------------------------- 가입 약관 동의
def test_agreements_start_empty(store, me):
    a = store.get_agreements(me)
    assert a["version"] is None and a["all_required_agreed"] is False
    assert [i["key"] for i in a["items"]] == ["terms", "privacy", "recording_ai", "photo_ai", "camera", "photo",
                                              "notification"]
    assert [i["required"] for i in a["items"]] == [True, True, True, True, False, False, False]
    assert "OpenAI" in a["items"][3]["description"]


def test_agree_and_withdraw(store, me):
    a = store.put_agreements(me, "2026-12", {"terms": True, "privacy": True, "recording_ai": True, "photo_ai": True,
                                       "camera": True})
    assert a["all_required_agreed"] is True and a["version"] == "2026-12"
    by_key = {i["key"]: i for i in a["items"]}
    assert by_key["camera"]["agreed"] and by_key["camera"]["agreed_at"]
    assert by_key["photo"]["agreed"] is False

    a = store.put_agreements(me, "2026-12", {"recording_ai": False})     # 철회 (보낸 항목만 바뀜)
    by_key = {i["key"]: i for i in a["items"]}
    assert by_key["recording_ai"]["agreed"] is False and by_key["recording_ai"]["agreed_at"] is None
    assert by_key["terms"]["agreed"] and by_key["camera"]["agreed"]
    assert a["all_required_agreed"] is False


@pytest.mark.parametrize("version,items", [
    ("", {"terms": True}),
    ("2026-12", {"marketing": True}),
])
def test_agreements_validation(store, me, version, items):
    with pytest.raises(ApiError) as e:
        store.put_agreements(me, version, items)
    assert e.value.status == 400


# ---------------------------------------------------------------- HTTP
def test_http_invite_and_agreements(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    c = TestClient(create_app(MockStore()))

    def login(device):
        tok = c.post("/v1/auth/device", json={"device_id": device}).json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}

    host, guest = login("http-host-device-1"), login("http-guest-device-1")
    gid = c.post("/v1/groups", json={"name": "QR 모임", "invitee_ids": [demo("minji")]}, headers=host).json()["id"]

    inv = c.post(f"/v1/groups/{gid}/invite-code", headers=host)
    assert inv.status_code == 201
    code = inv.json()["code"]
    assert c.get(f"/v1/invites/{code}", headers=guest).json()["group"]["name"] == "QR 모임"
    assert c.post(f"/v1/invites/{code}/join", headers=guest).status_code == 200
    assert c.get(f"/v1/groups/{gid}", headers=guest).status_code == 200      # 이제 모임 멤버
    bad = c.post("/v1/invites/NOTACODE/join", headers=guest)
    assert bad.status_code == 404 and bad.json()["error"]["code"] == "NOT_FOUND"

    put = c.put("/v1/me/agreements", headers=guest,
                json={"version": "2026-12", "items": {"terms": True, "privacy": True, "recording_ai": True,
                                                      "photo_ai": True}})
    assert put.status_code == 200 and put.json()["all_required_agreed"] is True
    assert c.get("/v1/me/agreements", headers=guest).json()["version"] == "2026-12"


# ---------------------------------------------------------------- 가입 때 받은 녹음 동의로 세션 시작
ALL_REQUIRED = {"terms": True, "privacy": True, "recording_ai": True, "photo_ai": True}


def joined_group_with_guest(store, me):
    gid = store.create_group(me, "녹음 모임", [demo("soyeon")])["id"]
    code = store.create_invite_code(me, gid)["code"]
    guest = outsider(store, 20)
    store.join_by_invite(guest, code)
    return gid, guest


def test_signup_consent_makes_session_ready(store, me):
    gid, guest = joined_group_with_guest(store, me)
    store.put_agreements(me, "2026-12", ALL_REQUIRED)
    store.put_agreements(guest, "2026-12", ALL_REQUIRED)
    s = store.create_session(me, gid, [guest], creator_consent=False)
    assert s["status"] == "ready" and s["all_agreed"] is True
    assert store.list_consent_requests(guest) == []
    store.set_duration(me, s["id"], 600)
    assert store.start_recording(me, s["id"])["status"] == "recording"


def test_without_signup_consent_still_waits(store, me):
    gid, guest = joined_group_with_guest(store, me)
    store.put_agreements(me, "2026-12", ALL_REQUIRED)
    s = store.create_session(me, gid, [guest], creator_consent=False)
    assert s["status"] == "waiting_consent"
    by_id = {p["user_id"]: p["consent_status"] for p in s["participants"]}
    assert by_id == {me: "agreed", guest: "pending"}
    store.set_duration(me, s["id"], 600)
    with pytest.raises(ApiError) as e:
        store.start_recording(me, s["id"])
    assert e.value.code == "CONSENT_INCOMPLETE"


def test_withdraw_recording_ai_discards_ready_session(store, me):
    gid, guest = joined_group_with_guest(store, me)
    store.put_agreements(me, "2026-12", ALL_REQUIRED)
    store.put_agreements(guest, "2026-12", ALL_REQUIRED)
    sid = store.create_session(me, gid, [guest], creator_consent=False)["id"]
    store.put_agreements(guest, "2026-12", {"recording_ai": False})
    assert store.get_session(me, sid)["status"] == "discarded"
    # 철회 뒤 새 세션은 다시 동의를 기다린다
    assert store.create_session(me, gid, [guest], creator_consent=False)["status"] == "waiting_consent"


def test_cannot_withdraw_recording_ai_while_recording(store, me):
    gid, guest = joined_group_with_guest(store, me)
    store.put_agreements(me, "2026-12", ALL_REQUIRED)
    store.put_agreements(guest, "2026-12", ALL_REQUIRED)
    sid = store.create_session(me, gid, [guest], creator_consent=False)["id"]
    store.set_duration(me, sid, 600)
    store.start_recording(me, sid)
    with pytest.raises(ApiError) as e:
        store.put_agreements(guest, "2026-12", {"recording_ai": False})
    assert e.value.status == 409
    assert store.get_agreements(guest)["all_required_agreed"] is True
