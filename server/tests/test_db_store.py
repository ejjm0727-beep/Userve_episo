"""DB 저장소만의 확인: 서버를 다시 켜도 데이터가 남는지, STORE=db 설정으로 켜지는지."""

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.db.store import SqlStore
from app.mock import seed
from tests.test_db import alembic_config

MANGWON = seed.demo_id("group:mangwon")
SOYEON = seed.demo_id("user:soyeon")


def make(url: str, **kw) -> SqlStore:
    return SqlStore(create_engine(url), secret_key="test-secret", seed_demo=True, **kw)


def test_data_survives_restart(tmp_path):
    url = f"sqlite:///{tmp_path / 'persist.db'}"
    first = make(url, create_tables=True)
    me = first.auth_device("persist-device-01")["user_id"]
    first.put_profile(me, "정하은")
    s = first.create_session(me, MANGWON, [SOYEON], creator_consent=True)
    first.consent(SOYEON, s["id"], True)
    first.set_duration(me, s["id"], 120)
    first.start_recording(me, s["id"])
    first.upload_recording(me, s["id"], "audio/wav", b"0" * 100, 60_000)
    first.analyze(me, s["id"])
    first.assign_speakers(me, s["id"], {"A": me, "B": SOYEON})
    cand = first.get_candidates(me, s["id"])[0]
    ep = first.create_episode(me, s["id"], cand["id"], "retro-anime")
    first.save_episode(me, ep["id"])

    # 서버 재시작 = 새 저장소 객체, 같은 DB
    second = make(url)
    again = second.auth_device("persist-device-01")
    assert again["user_id"] == me and again["is_new"] is False
    assert second.get_me(me)["display_name"] == "정하은"
    eps = second.group_episodes(me, MANGWON)
    assert eps[0]["episode_no"] == 4 and eps[0]["title"] == cand["title"]
    assert second.get_session(me, s["id"])["status"] == "analyzed"


def test_token_from_other_secret_is_rejected(tmp_path):
    url = f"sqlite:///{tmp_path / 'tok.db'}"
    a = make(url, create_tables=True)
    token = a.auth_device("token-device-01")["access_token"]
    assert a.user_for_token(token)
    b = SqlStore(create_engine(url), secret_key="another-secret")
    try:
        b.user_for_token(token)
        raise AssertionError("다른 서명 키의 토큰이 통과하면 안 됨")
    except Exception as exc:  # ApiError 401
        assert getattr(exc, "status", None) == 401


def test_device_id_is_not_stored_raw(tmp_path):
    url = f"sqlite:///{tmp_path / 'dev.db'}"
    store = make(url, create_tables=True)
    store.auth_device("my-raw-device-id-123")
    from sqlalchemy import text
    with create_engine(url).connect() as conn:
        subjects = [r[0] for r in conn.execute(text("SELECT provider_subject FROM auth_identities"))]
    assert subjects and all("my-raw-device-id-123" not in s for s in subjects)


def test_app_runs_with_store_db_setting(monkeypatch, tmp_path):
    """STORE=db + alembic 으로 만든 DB → API 가 그 DB에 저장한다 (맥에서 MySQL 로 하는 것과 같은 순서)."""
    from app.core.config import get_settings
    from app.db import session as db_session
    from app.main import create_app

    url = f"sqlite:///{tmp_path / 'app.db'}"
    command.upgrade(alembic_config(url), "head")
    for k, v in {"STORE": "db", "DATABASE_URL": url, "PURGE_INTERVAL_SEC": "0"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    db_session.get_engine.cache_clear()
    db_session.get_sessionmaker.cache_clear()
    try:
        c = TestClient(create_app())
        tok = c.post("/v1/auth/device", json={"device_id": "setting-device-01"}).json()["access_token"]
        groups = c.get("/v1/groups", headers={"Authorization": f"Bearer {tok}"}).json()["items"]
        assert {g["name"] for g in groups} == {"망원동 삼총사", "한강 산책부", "점심 원정대"}
        assert len(c.get("/v1/comic-styles", headers={"Authorization": f"Bearer {tok}"}).json()["items"]) == 3
    finally:
        get_settings.cache_clear()
        db_session.get_engine.cache_clear()
        db_session.get_sessionmaker.cache_clear()
