import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router, dev_router
from app.core.config import get_settings
from app.core.errors import ApiError
from app.mock.store import MockStore

Store = MockStore  # SqlStore 도 같은 메서드를 가진다 (app/db/store.py)

DEV_ENVS = {"local", "test"}
log = logging.getLogger("episo")


async def purge_loop(store: Store, interval_sec: int) -> None:
    """보관 기간(기본 7일)이 지난 녹음 원본을 주기적으로 삭제한다.

    목업 단계라 서버 안에서 돈다. 작업 큐(1안: Celery)가 붙으면 그쪽 예약 작업으로 옮긴다.
    """
    while True:
        removed = await asyncio.to_thread(store.purge_expired_recordings)  # DB 작업이 서버를 막지 않게
        if removed:
            log.info("보관 기간이 지난 녹음 원본 %d개 삭제", removed)
        await asyncio.sleep(interval_sec)


def make_store(settings) -> Store:
    """설정 STORE 에 따라 저장소를 고른다. mock = 메모리, db = MySQL."""
    if settings.store == "db":
        from app.db.session import get_engine
        from app.db.store import SqlStore

        if settings.app_env not in DEV_ENVS and settings.secret_key == "dev-only-change-me":
            raise RuntimeError("배포 환경에서는 SECRET_KEY 를 반드시 설정해야 합니다 (.env)")
        from app.core.files import LocalFileStorage

        return SqlStore(get_engine(), secret_key=settings.secret_key,
                        retention_days=settings.recording_retention_days,
                        seed_demo=settings.app_env in DEV_ENVS,
                        file_storage=LocalFileStorage(settings.storage_dir))
    if settings.store != "mock":
        raise RuntimeError(f"STORE 는 mock 또는 db 여야 합니다: {settings.store!r}")
    return MockStore(retention_days=settings.recording_retention_days)


def create_app(store: Store | None = None) -> FastAPI:
    settings = get_settings()
    store = store or make_store(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        task = None
        if settings.purge_interval_sec > 0:
            task = asyncio.create_task(purge_loop(store, settings.purge_interval_sec))
        yield
        if task:
            task.cancel()

    where = "MySQL 에 저장됩니다" if settings.store == "db" else "메모리에만 있고 서버를 다시 켜면 처음 상태로 돌아갑니다"
    app = FastAPI(title="episo API", version="0.1.0", lifespan=lifespan,
                  description=f"저장소: {settings.store} — 데이터는 {where}. 녹음·사진 파일은 STORE=db 면 STORAGE_DIR 폴더, mock 이면 메모리에 둡니다. 분석·웹툰 생성은 아직 예시 결과입니다.")
    app.state.store = store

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
