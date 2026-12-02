"""모든 API 라우터를 한곳에 모읍니다. 새 기능은 routes/ 에 파일을 만들고 여기에 등록합니다."""

from fastapi import APIRouter

from app.api.routes import health, v1_account, v1_episodes, v1_invites, v1_sessions, v1_social

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(v1_account.router)
api_router.include_router(v1_social.router)
api_router.include_router(v1_sessions.router)
api_router.include_router(v1_episodes.router)
api_router.include_router(v1_invites.router)

# 데모용 시뮬레이션 API. APP_ENV 가 local/test 일 때만 main.py 에서 등록한다.
dev_router = v1_episodes.dev_router
