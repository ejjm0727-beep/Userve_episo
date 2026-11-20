from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """서버가 살아 있는지 확인합니다."""
    return {"status": "ok", "env": get_settings().app_env}
