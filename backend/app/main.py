import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.db import check_db_connection, dispose_engine, get_db, get_session_factory
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimitMiddleware, SecurityHeadersMiddleware
from app.worker.main import _build_worker_id
from app.worker.scheduler import run_worker_loop

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info(
        "Starting ScoutRadar API",
        extra={"environment": settings.app_env, "embedded_worker": settings.embedded_worker},
    )

    stop_event: asyncio.Event | None = None
    worker_task: asyncio.Task[None] | None = None
    if settings.embedded_worker:
        stop_event = asyncio.Event()
        worker_id = _build_worker_id(settings.worker_id)
        worker_task = asyncio.create_task(
            run_worker_loop(
                get_session_factory(),
                stop_event=stop_event,
                worker_id=worker_id,
                poll_interval_seconds=settings.worker_poll_interval_seconds,
                batch_size=settings.worker_batch_size,
                concurrency=settings.worker_concurrency,
                lease_seconds=settings.worker_lease_seconds,
                allow_private_targets=settings.allow_private_network_targets,
            )
        )
        logger.info("Embedded monitoring worker started", extra={"worker_id": worker_id})

    try:
        yield
    finally:
        if stop_event is not None and worker_task is not None:
            stop_event.set()
            with contextlib.suppress(TimeoutError, asyncio.CancelledError):
                await asyncio.wait_for(worker_task, timeout=10)
        await dispose_engine()
        logger.info("Shutting down ScoutRadar API")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        enabled=settings.rate_limit_enabled and settings.app_env != "testing",
        general_limit=settings.rate_limit_requests_per_minute,
        auth_limit=settings.rate_limit_auth_per_minute,
        ai_limit=settings.rate_limit_ai_per_minute,
    )

    register_exception_handlers(app)

    @app.get("/health", tags=["health"])
    async def liveness() -> dict[str, str]:
        return {
            "status": "ok",
            "service": settings.app_name,
            "environment": settings.app_env,
        }

    @app.get("/health/ready", tags=["health"])
    async def readiness(db: AsyncSession = Depends(get_db)) -> JSONResponse:
        try:
            await check_db_connection(db)
        except Exception:
            logger.exception("Database readiness check failed")
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "unhealthy", "database": "unavailable"},
            )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready", "database": "ok"},
        )

    app.include_router(api_router)
    return app


app = create_app()
