"""DB 연결. 접속 주소는 .env 의 DATABASE_URL 에서 읽는다.

예) mysql+pymysql://episo:비밀번호@localhost:3306/episo?charset=utf8mb4
테스트·CI에서는 MySQL 없이 sqlite 로 같은 테이블을 만들어 확인한다.
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def normalize_url(url: str) -> str:
    """MySQL 주소에 charset 이 없으면 utf8mb4 를 붙인다 (한글·이모지 보호)."""
    if url.startswith("mysql") and "charset=" not in url:
        url += ("&" if "?" in url else "?") + "charset=utf8mb4"
    return url


def make_engine(url: str) -> Engine:
    url = normalize_url(url)
    kwargs = {"pool_pre_ping": True} if url.startswith("mysql") else {}
    return create_engine(url, **kwargs)


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().database_url)


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """라우트에서 Depends(get_db) 로 쓰는 DB 세션."""
    db = get_sessionmaker()()
    try:
        yield db
    finally:
        db.close()


def check_connection(engine: Engine | None = None) -> tuple[bool, str]:
    """DB에 접속되는지 확인한다. (성공 여부, 메시지) — 비밀번호 등 접속 정보는 메시지에 넣지 않는다."""
    try:
        with (engine or get_engine()).connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "ok"
    except Exception as exc:  # 접속 실패 원인만 짧게
        return False, type(exc).__name__
