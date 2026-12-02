"""라우트에서 공통으로 쓰는 의존성: 저장소, 현재 사용자."""

from fastapi import Depends, Header, Request

from app.core import errors
from app.mock.store import MockStore


def get_store(request: Request) -> MockStore:
    return request.app.state.store


def get_ai_runner(request: Request):
    """AI 분석 진행기 (AI_MODE=remote 일 때만, 아니면 None)."""
    return getattr(request.app.state, "ai_runner", None)


def current_user(
    authorization: str | None = Header(default=None),
    store: MockStore = Depends(get_store),
) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise errors.unauthorized()
    return store.user_for_token(authorization.split(" ", 1)[1].strip())
