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
# 개발 중에 허용하는 웹 주소: 내 PC(localhost)와 Cloudflare 임시 터널(폰 시험용, https)
DEV_ORIGIN_REGEX = r"http://(localhost|127\.0\.0\.1)(:\d+)?|https://[a-z0-9-]+\.trycloudflare\.com"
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


async def ai_sweep_loop(runner, interval_sec: int) -> None:
    """AI 서버 쪽 지우기·사진 회수를 주기적으로 다시 시도한다 (AI 서버가 꺼져 있었거나 처리 중이었을 때)."""
    while True:
        try:
            await asyncio.to_thread(runner.sweep)
        except Exception:
            log.exception("AI 정리 작업 오류")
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


def make_ai(settings):
    """설정 AI_MODE 에 따라 AI 서버 연결을 만든다. mock 이면 None (예시 분석 결과)."""
    if settings.ai_mode == "mock":
        return None
    if settings.ai_mode != "remote":
        raise RuntimeError(f"AI_MODE 는 mock 또는 remote 여야 합니다: {settings.ai_mode!r}")
    from app.ai.client import HttpAiClient

    return HttpAiClient(settings.ai_base_url, settings.ai_team_key)


def create_app(store: Store | None = None, ai=None, runner=None) -> FastAPI:
    settings = get_settings()
    store = store or make_store(settings)
    ai = ai or make_ai(settings)
    if ai is not None:
        from app.ai.runner import AnalysisRunner

        store.ai = ai
        runner = runner or AnalysisRunner(store, ai)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        task = None
        if settings.purge_interval_sec > 0:
            task = asyncio.create_task(purge_loop(store, settings.purge_interval_sec))
        sweep_task = None
        if runner is not None:
            resumed = await asyncio.to_thread(runner.resume)
            if resumed:
                log.info("분석 중이던 세션 %d개를 이어서 확인", resumed)
            if settings.ai_sweep_interval_sec > 0:
                sweep_task = asyncio.create_task(ai_sweep_loop(runner, settings.ai_sweep_interval_sec))
        yield
        if task:
            task.cancel()
        if sweep_task:
            sweep_task.cancel()
        if runner is not None:
            runner.shutdown()

    where = "MySQL 에 저장됩니다" if settings.store == "db" else "메모리에만 있고 서버를 다시 켜면 처음 상태로 돌아갑니다"
    app = FastAPI(title="episo API", version="0.1.0", lifespan=lifespan,
                  description=f"저장소: {settings.store} — 데이터는 {where}. 녹음·사진 파일은 STORE=db 면 STORAGE_DIR 폴더, mock 이면 메모리에 둡니다. 분석·웹툰: {'AI 서버(' + settings.ai_base_url + ')' if ai else '예시 결과(AI_MODE=mock)'}. 로그인이 필요한 API는 오른쪽 위 Authorize 에 access_token 을 한 번 넣으면 모두 적용됩니다.")
    app.state.store = store
    app.state.ai_runner = runner

    if runner is not None:
        @app.middleware("http")
        async def kick_ai_sweep(request, call_next):
            """지우기·탈퇴·사진 변경 같은 요청이 끝나면 AI 쪽 정리를 바로 한 번 돌린다 (30초를 기다리지 않게)."""
            response = await call_next(request)
            if request.method != "GET" and response.status_code < 400:
                runner.submit_sweep()
            return response

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=exc.body())

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        message = f"입력값을 확인해 주세요: {where}" if where else "입력값을 확인해 주세요."
        return JSONResponse(status_code=400, content={"error": {"code": "VALIDATION_ERROR", "message": message}})

    # 앱을 웹(브라우저)으로 띄울 때만 필요하다 (휴대폰 앱은 CORS 와 상관없음)
    origins = [o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip()]
    dev = settings.app_env in DEV_ENVS
    if origins or dev:
        app.add_middleware(CORSMiddleware, allow_origins=origins,
                           allow_origin_regex=DEV_ORIGIN_REGEX if dev else None,
                           allow_methods=["*"], allow_headers=["*"])
    if dev:
        app.include_router(dev_router)

    app.include_router(api_router)
    return app


app = create_app()
