"""DB 테이블 정의·마이그레이션 테스트.

MySQL 없이도 돌도록 sqlite 로 확인한다. (실제 MySQL 확인은 각자 PC에서 `alembic upgrade head`)
"""

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.base import Base
from app.db.session import normalize_url

SERVER_DIR = __import__("pathlib").Path(__file__).resolve().parents[1]


def alembic_config(url: str) -> Config:
    cfg = Config(str(SERVER_DIR / "alembic.ini"))
    cfg.cmd_opts = type("Opts", (), {"x": [f"url={url}"]})()
    return cfg


@pytest.fixture
def db_url(tmp_path):
    return f"sqlite:///{tmp_path / 'episo-test.db'}"


def test_has_17_tables_and_no_judgement_columns():
    assert len(m.ALL_TABLES) == 17
    forbidden = ("emotion", "mood", "drunk", "intox", "sentiment", "mental")
    for table in Base.metadata.tables.values():
        for col in table.columns:
            assert not any(word in col.name for word in forbidden), f"{table.name}.{col.name}"


def test_migration_creates_tables_and_matches_models(db_url):
    command.upgrade(alembic_config(db_url), "head")
    engine = create_engine(db_url)

    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == set(m.ALL_TABLES)

    # 모델(models.py)과 마이그레이션 결과가 같은지: 모델만 고치고 마이그레이션을 안 만들면 여기서 실패한다
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], f"모델과 마이그레이션이 다릅니다. `alembic revision --autogenerate` 필요: {diff}"

    with Session(engine) as s:
        keys = s.scalars(select(m.ComicStyle.key).order_by(m.ComicStyle.key)).all()
    assert keys == ["3d-anime", "kitsch-doodle", "retro-anime"]


def test_migration_downgrade(db_url):
    cfg = alembic_config(db_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    tables = set(inspect(create_engine(db_url)).get_table_names()) - {"alembic_version"}
    assert tables == set()


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(m.ComicStyle(key="retro-anime", name="레트로 애니툰", description="d", image="i"))
        s.commit()
        yield s


def make_group(s: Session) -> tuple[m.User, m.Group]:
    user = m.User(display_name="정하은", handle="@haeun")
    group = m.Group(name="망원동 삼총사")
    s.add_all([user, group])
    s.flush()
    s.add(m.GroupMember(group_id=group.id, user_id=user.id, role="owner", status="joined"))
    s.commit()
    return user, group


def test_defaults_follow_mvp_decisions(session):
    user, group = make_group(session)
    ep = m.Episode(group_id=group.id, title="비 오는 날", style_key="retro-anime", created_by=user.id)
    session.add(ep)
    session.commit()
    assert ep.visibility == "group"        # 모임 멤버 자동 공유
    assert ep.status == "generating"
    assert ep.episode_no is None           # 저장할 때 번호가 붙는다


def test_handle_is_unique(session):
    session.add_all([m.User(handle="@same"), m.User(handle="@same")])
    with pytest.raises(IntegrityError):
        session.commit()


def test_episode_no_unique_per_group(session):
    user, group = make_group(session)
    session.add_all([
        m.Episode(group_id=group.id, title="1화", style_key="retro-anime", status="saved", episode_no=1),
        m.Episode(group_id=group.id, title="또 1화", style_key="retro-anime", status="saved", episode_no=1),
    ])
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("bad", [
    lambda g, u: m.RecordingSession(group_id=g.id, status="partying"),
    lambda g, u: m.Episode(group_id=g.id, title="x", style_key="retro-anime", visibility="everyone"),
    lambda g, u: m.Speaker(session_id="s", label="E"),
])
def test_status_values_are_checked(session, bad):
    user, group = make_group(session)
    session.add(bad(group, user))
    with pytest.raises(IntegrityError):
        session.commit()


def test_panels_ordered_and_limited_to_four(session):
    user, group = make_group(session)
    ep = m.Episode(group_id=group.id, title="4컷", style_key="retro-anime")
    ep.panels = [m.Panel(panel_order=o, dialogue=f"{o}번 대사") for o in (3, 1, 4, 2)]
    session.add(ep)
    session.commit()
    session.expire_all()
    assert [p.panel_order for p in session.get(m.Episode, ep.id).panels] == [1, 2, 3, 4]

    session.add(m.Panel(episode_id=ep.id, panel_order=5, dialogue="다섯 번째"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_mysql_url_gets_utf8mb4():
    assert normalize_url("mysql+pymysql://u:p@localhost:3306/episo").endswith("?charset=utf8mb4")
    assert normalize_url("mysql+pymysql://u:p@h/episo?x=1") == "mysql+pymysql://u:p@h/episo?x=1&charset=utf8mb4"
    assert normalize_url("sqlite://") == "sqlite://"


def test_health_db(monkeypatch, tmp_path):
    from app.core.config import get_settings
    from app.db import session as db_session
    from app.main import create_app

    def use(url):
        monkeypatch.setenv("DATABASE_URL", url)
        monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
        get_settings.cache_clear()
        db_session.get_engine.cache_clear()
        db_session.get_sessionmaker.cache_clear()
        return TestClient(create_app())

    ok = use(f"sqlite:///{tmp_path / 'h.db'}").get("/health/db")
    assert ok.status_code == 200 and ok.json() == {"db": "ok"}

    bad = use("mysql+pymysql://episo:secret-pw@127.0.0.1:1/episo").get("/health/db")
    assert bad.status_code == 503 and bad.json()["db"] == "error"
    assert "secret-pw" not in bad.text                     # 비밀번호가 응답에 새지 않음

    get_settings.cache_clear()
    db_session.get_engine.cache_clear()
    db_session.get_sessionmaker.cache_clear()


def test_sqlite_enforces_text_roundtrip_korean(session):
    session.add(m.User(display_name="이모지😀한글", handle="@emoji"))
    session.commit()
    got = session.execute(text("SELECT display_name FROM users WHERE handle='@emoji'")).scalar()
    assert got == "이모지😀한글"
