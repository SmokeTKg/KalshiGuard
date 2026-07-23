"""Construye el planificador de tareas periódicas (sección 43).

Deliberadamente simple: APScheduler con trabajos de intervalo fijo, cada uno
idempotente y con bloqueo implícito (`max_instances=1`, sección 43: "Tener
bloqueo para evitar duplicación") para que una ejecución lenta no se solape
con la siguiente. Se puede desactivar por completo con
`ENABLE_BACKGROUND_JOBS=false`.
"""

from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.workers.ingestion_jobs import IngestionJobs


def build_scheduler(
    settings: Settings, session_factory: async_sessionmaker[AsyncSession]
) -> AsyncIOScheduler:
    jobs = IngestionJobs(
        session_factory=session_factory,
        kalshi_base_url=settings.kalshi_base_url,
        binance_base_url=settings.binance_base_url,
    )

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        jobs.run_market_discovery,
        "interval",
        seconds=settings.market_refresh_seconds,
        id="market_discovery",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        jobs.run_kalshi_snapshots,
        "interval",
        seconds=settings.market_refresh_seconds,
        id="kalshi_snapshots",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        jobs.run_binance_tick,
        "interval",
        seconds=settings.binance_tick_seconds,
        id="binance_tick",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        jobs.run_binance_orderbook_refresh,
        "interval",
        seconds=settings.binance_orderbook_refresh_seconds,
        id="binance_orderbook_refresh",
        max_instances=1,
        coalesce=True,
    )
    return scheduler
