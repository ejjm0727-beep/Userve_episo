"""라우트에서 공통으로 쓰는 의존성: 저장소, 현재 사용자."""

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import errors
from app.mock.store import MockStore


def get_store(request: Request) -> MockStore:
    return request.app.state.store


def get_ai_runner(request: Request):
    """AI 분석 진행기 (AI_MODE=remote 일 때만, 아니면 None)."""
    return getattr(request.app.state, "ai_runner", None)


# /docs 에 Authorize 버튼을 띄우는 보안 스킴. 헤더가 없거나 Bearer 가 아니면 None 을 받아
# 우리 형식의 401(UNAUTHORIZED)로 응답한다 (FastAPI 기본 403 응답을 쓰지 않는다).
bearer = HTTPBearer(auto_error=False, description="POST /v1/auth/device 로 받은 access_token 을 넣으세요 ('Bearer ' 없이 토큰만).")


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    store: MockStore = Depends(get_store),
) -> str:
    if credentials is None or not credentials.credentials.strip():
        raise errors.unauthorized()
    return store.user_for_token(credentials.credentials.strip())
