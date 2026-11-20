"""모든 API 라우터를 한곳에 모읍니다. 새 기능은 routes/ 에 파일을 만들고 여기에 등록합니다."""

from fastapi import APIRouter

from app.api.routes import health

api_router = APIRouter()
api_router.include_router(health.router)
