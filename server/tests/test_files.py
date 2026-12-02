"""녹음·사진 파일 저장 테스트: 저장되고, 지울 때 파일도 지워지고, 권한 있는 사람만 사진을 받는다."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core import files
from app.core.errors import ApiError
from app.core.files import LocalFileStorage
from app.main import create_app
from app.mock import seed
from app.mock.store import MockStore

MANGWON = seed.demo_id("group:mangwon")
SOYEON = seed.demo_id("user:soyeon")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
AUDIO = b"fake-m4a-" * 50


@pytest.fixture(params=["mock", "db"])
def store(request, tmp_path):
    disk = LocalFileStorage(tmp_path / "files")
    if request.param == "mock":
        return MockStore(file_storage=disk)
    from sqlalchemy import create_engine

    from app.db.store import SqlStore
    return SqlStore(create_engine(f"sqlite:///{tmp_path / 'files.db'}"), secret_key="test-secret",
                    seed_demo=True, create_tables=True, file_storage=disk)


@pytest.fixture
def me(store):
    uid = store.auth_device("files-me-device-01")["user_id"]
    store.put_profile(uid, "정하은")
    return uid


def stored(store) -> list[str]:
    root = store.files.root
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def uploaded_session(store, me) -> str:
    sid = store.create_session(me, MANGWON, [SOYEON], creator_consent=True)["id"]
    store.consent(SOYEON, sid, True)
    store.set_duration(me, sid, 120)
    store.start_recording(me, sid)
    store.upload_recording(me, sid, "audio/mp4", AUDIO, 60_000)
    return sid


# ---------------------------------------------------------------- 저장소 자체
def test_local_storage_roundtrip(tmp_path):
    disk = LocalFileStorage(tmp_path)
    disk.put("recordings/abc.m4a", b"hello")
    assert disk.get("recordings/abc.m4a") == b"hello"
    disk.delete("recordings/abc.m4a")
    disk.delete("recordings/abc.m4a")        # 두 번 지워도 오류 없음
    assert disk.get("recordings/abc.m4a") is None
    assert not list(tmp_path.rglob(".upload-*"))


@pytest.mark.parametrize("key", ["../etc/passwd", "recordings/../x", "other/abc", "recordings/a/b", ""])
def test_bad_keys_rejected(tmp_path, key):
    with pytest.raises(ValueError):
        LocalFileStorage(tmp_path).put(key, b"x")


# ---------------------------------------------------------------- 녹음
def test_recording_saved_and_deleted_on_request(store, me):
    sid = uploaded_session(store, me)
    assert stored(store) == [f"recordings/{sid}.m4a"]
    assert store.files.get(f"recordings/{sid}.m4a") == AUDIO
    store.delete_recording(SOYEON, sid)       # 참여자 누구나 원본 삭제 요청
    assert stored(store) == []


def test_recording_deleted_on_discard(store, me):
    sid = uploaded_session(store, me)
    store.discard_session(me, sid)
    assert stored(store) == []


def test_recording_deleted_after_retention(store, me):
    sid = uploaded_session(store, me)
    store.analyze(me, sid)
    assert store.purge_expired_recordings(datetime.now(timezone.utc) + timedelta(days=6)) == 0
    assert stored(store) == [f"recordings/{sid}.m4a"]
    assert store.purge_expired_recordings(datetime.now(timezone.utc) + timedelta(days=8)) == 1
    assert stored(store) == []


@pytest.mark.parametrize("content_type,data,status", [
    ("audio/m4a", b"", 400),
    ("video/mp4", AUDIO, 400),
    ("text/plain", AUDIO, 400),
])
def test_recording_validation(store, me, content_type, data, status):
    sid = store.create_session(me, MANGWON, [SOYEON], creator_consent=True)["id"]
    store.consent(SOYEON, sid, True)
    store.set_duration(me, sid, 120)
    store.start_recording(me, sid)
    with pytest.raises(ApiError) as e:
        store.upload_recording(me, sid, content_type, data, None)
    assert e.value.status == status
    assert stored(store) == []


# ---------------------------------------------------------------- 사진
def test_photo_saved_replaced_and_deleted(store, me):
    first = store.put_photo(me, "image/png", PNG, ai_reference_consent=True)
    assert first["photo_url"].startswith(f"/v1/users/{me}/photo?v=")
    assert len(stored(store)) == 1
    second = store.put_photo(me, "image/jpeg", b"\xff\xd8jpeg", ai_reference_consent=True)
    assert second["photo_url"] != first["photo_url"]
    assert len(stored(store)) == 1 and stored(store)[0].endswith(".jpg")   # 예전 사진 파일은 지움
    assert store.get_me(me)["photo_url"] == second["photo_url"]
    store.delete_photo(me)
    assert stored(store) == [] and store.get_me(me)["photo_url"] is None


def test_photo_rejects_other_types(store, me):
    with pytest.raises(ApiError) as e:
        store.put_photo(me, "image/gif", b"GIF89a", ai_reference_consent=True)
    assert e.value.status == 400
    assert stored(store) == []


def test_photo_visibility(store, me):
    store.put_photo(me, "image/png", PNG, ai_reference_consent=True)
    data, ctype = store.get_user_photo(me, me)
    assert data == PNG and ctype == "image/png"
    assert store.get_user_photo(SOYEON, me)[0] == PNG              # 친구
    stranger = store.auth_device("files-stranger-01")["user_id"]
    store.put_profile(stranger, "모르는사람")
    for g in store.list_groups(stranger):                          # 데모 모임에서 나가 '같은 모임' 관계를 없앰
        store.leave_group(stranger, g["id"])
    with pytest.raises(ApiError) as e:
        store.get_user_photo(stranger, me)                         # 친구도, 같은 모임도 아님
    assert e.value.status == 404
    gid = store.create_group(me, "사진 모임", [SOYEON])["id"]
    store.join_by_invite(stranger, store.create_invite_code(me, gid)["code"])
    assert store.get_user_photo(stranger, me)[0] == PNG            # 같은 모임 멤버


def test_delete_me_removes_files(store, me):
    store.put_photo(me, "image/png", PNG, ai_reference_consent=True)
    uploaded_session(store, me)
    assert len(stored(store)) == 2
    store.delete_me(me)
    assert stored(store) == []


# ---------------------------------------------------------------- HTTP
def test_http_photo_upload_download_and_limit(monkeypatch):
    from app.api.routes import v1_account
    from app.core.config import get_settings
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    c = TestClient(create_app(MockStore()))
    tok = c.post("/v1/auth/device", json={"device_id": "files-http-device-1"}).json()["access_token"]
    auth = {"Authorization": f"Bearer {tok}"}

    up = c.put("/v1/me/photo", files={"file": ("me.png", PNG, "image/png")},
               data={"ai_reference_consent": "true"}, headers=auth)
    assert up.status_code == 200
    got = c.get(up.json()["photo_url"], headers=auth)
    assert got.status_code == 200 and got.content == PNG and got.headers["content-type"] == "image/png"
    assert c.get(up.json()["photo_url"]).status_code == 401          # 로그인 필요

    monkeypatch.setattr(v1_account, "MAX_PHOTO_BYTES", 10)
    big = c.put("/v1/me/photo", files={"file": ("big.png", PNG, "image/png")},
                data={"ai_reference_consent": "true"}, headers=auth)
    assert big.status_code == 413 and big.json()["error"]["code"] == "FILE_TOO_LARGE"
    assert files.base_type("audio/mp4; codecs=mp4a") == "audio/mp4"
