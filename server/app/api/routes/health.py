from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.session import check_connection

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """서버가 살아 있는지 확인합니다."""
    return {"status": "ok", "env": get_settings().app_env}


@router.get("/health/db")
def health_db():
    """DB(MySQL)에 접속되는지 확인합니다. 실패하면 503 과 실패 종류만 돌려줍니다 (접속 정보는 노출하지 않음)."""
    ok, detail = check_connection()
    if ok:
        return {"db": "ok"}
    return JSONResponse(status_code=503, content={"db": "error", "reason": detail})
