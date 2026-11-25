from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router, dev_router
from app.core.config import get_settings
from app.core.errors import ApiError
from app.mock.store import MockStore

DEV_ENVS = {"local", "test"}


def create_app(store: MockStore | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="episo API", version="0.1.0",
                  description="목업 단계: 데이터는 메모리에만 있고 서버를 다시 켜면 처음 상태로 돌아갑니다.")
    # 지금은 목업 저장소를 쓴다. DB가 붙으면 같은 메서드를 가진 저장소로 바꿔 끼운다.
    app.state.store = store or MockStore()

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=exc.body())

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        message = f"입력값을 확인해 주세요: {where}" if where else "입력값을 확인해 주세요."
        return JSONResponse(status_code=400, content={"error": {"code": "VALIDATION_ERROR", "message": message}})

    if settings.app_env in DEV_ENVS:
        # 로컬에서 Flutter 웹(크롬)으로 붙여 볼 수 있게 허용. 배포 환경에서는 열지 않는다.
        app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
                           allow_methods=["*"], allow_headers=["*"])
        app.include_router(dev_router)

    app.include_router(api_router)
    return app


app = create_app()
