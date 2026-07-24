"""Punto de entrada de la aplicación KalshiGuard (backend)."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.bitcoin import router as bitcoin_router
from app.api.decisions import router as decisions_router
from app.api.health import router as health_router
from app.api.kalshi import router as kalshi_router
from app.api.markets import router as markets_router
from app.config import get_settings
from app.logging_config import configure_logging, get_logger
from app.models.base import get_session_factory
from app.security.http_middleware import RequestSizeLimitMiddleware, SecurityHeadersMiddleware
from app.workers.scheduler import build_scheduler

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    scheduler = None
    if settings.enable_background_jobs and settings.app_env != "test":
        scheduler = build_scheduler(settings, get_session_factory())
        scheduler.start()
        logger.info("planificador_iniciado")
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)
            logger.info("planificador_detenido")


app = FastAPI(
    title="KalshiGuard",
    description=(
        "Análisis de solo lectura de mercados de Bitcoin en Kalshi. No ejecuta operaciones."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)


@app.middleware("http")
async def correlation_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    correlation_id = request.headers.get("x-correlation-id", str(uuid.uuid4()))
    logger.bind(correlation_id=correlation_id)
    response = await call_next(request)
    response.headers["x-correlation-id"] = correlation_id
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("error_no_manejado", ruta=str(request.url), error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"error": "Ocurrió un error inesperado. Inténtalo de nuevo más tarde."},
    )


app.include_router(health_router, prefix="/api/v1")
app.include_router(markets_router, prefix="/api/v1")
app.include_router(decisions_router, prefix="/api/v1")
app.include_router(bitcoin_router, prefix="/api/v1")
app.include_router(kalshi_router, prefix="/api/v1")
