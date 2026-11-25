"""SQLAlchemy 기본 클래스와 공통 컬럼 도우미."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import CHAR, DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase, mapped_column

# 제약조건 이름 규칙: 마이그레이션에서 이름이 매번 같게 나오도록 고정한다.
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def new_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def uuid_pk():
    """UUID 기본키. MySQL에는 UUID 형식이 없어 CHAR(36) 문자열로 저장한다."""
    return mapped_column(CHAR(36), primary_key=True, default=new_uuid)


def created_at():
    return mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
