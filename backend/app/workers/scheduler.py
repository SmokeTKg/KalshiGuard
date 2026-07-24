"""Construye el planificador de tareas periódicas (sección 43).

Deliberadamente simple: APScheduler con trabajos de intervalo fijo, cada uno
idempotente y con bloqueo implícito (`max_instances=1`, sección 43: "Tener
bloqueo para evitar duplicación") para que una ejecución lenta no se solape
con la siguiente. Se puede desactivar por completo con
`ENABLE_BACKGROUND_JOBS=false`.

Excepción: el ciclo de decisión no usa intervalo sino un disparador `cron`
(`DECISION_SCHEDULE_MINUTES`, por defecto 14,29,44,59). La recolección de
datos sigue siendo continua para mantener el precio y el estado en vivo; lo
que se limita a esos minutos es la generación de la señal, una vez cada 15
minutos, un minuto antes del cierre de cada intervalo.

`misfire_grace_time` se fija explícitamente a un valor generoso (la mitad del
intervalo del trabajo). El valor por defecto de APScheduler es de solo 1
segundo: se comprobó en vivo contra producción que, con varios trabajos
compitiendo por el mismo bucle de eventos, `market_discovery` y
`kalshi_snapshots` (cada 60s) llegaban a "perderse" (misfire) por poco más de
1 segundo en *todos* los ciclos observados y quedaban permanentemente
descartados por `coalesce=True` — nunca llegaban a ejecutarse. Ver
docs/PLAN_DE_IMPLEMENTACION.md, registro de la fase 5.
"""

from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.workers.ingestion_jobs import IngestionJobs


def build_scheduler(
    settings: Settings, session_factory: async_sessionmaker[AsyncSession]
) -> AsyncIOScheduler:
    jobs = IngestionJobs(session_factory=session_factory, settings=settings)

    def grace(interval_seconds: int) -> int:
        return max(10, interval_seconds // 2)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        jobs.run_market_discovery,
        "interval",
        seconds=settings.market_refresh_seconds,
        id="market_discovery",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=grace(settings.market_refresh_seconds),
    )
    scheduler.add_job(
        jobs.run_kalshi_snapshots,
        "interval",
        seconds=settings.market_refresh_seconds,
        id="kalshi_snapshots",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=grace(settings.market_refresh_seconds),
    )
    scheduler.add_job(
        jobs.run_binance_tick,
        "interval",
        seconds=settings.binance_tick_seconds,
        id="binance_tick",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=grace(settings.binance_tick_seconds),
    )
    scheduler.add_job(
        jobs.run_binance_orderbook_refresh,
        "interval",
        seconds=settings.binance_orderbook_refresh_seconds,
        id="binance_orderbook_refresh",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=grace(settings.binance_orderbook_refresh_seconds),
    )
    scheduler.add_job(
        jobs.run_binance_candles,
        "interval",
        seconds=settings.binance_candles_refresh_seconds,
        id="binance_candles",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=grace(settings.binance_candles_refresh_seconds),
    )
    # El ciclo de decisión (la generación de la señal) NO corre en intervalo
    # como las tareas de ingesta: corre solo en los minutos configurados de
    # cada hora (14, 29, 44, 59 por defecto — una vez cada 15 min, un minuto
    # antes del cierre de cada intervalo). Entre esos minutos no se recalcula
    # ninguna decisión; el frontend muestra la última emitida y un contador
    # hasta la próxima. `coalesce=True` + `max_instances=1` garantizan que un
    # mismo minuto programado nunca dispare dos evaluaciones aunque el proceso
    # haya estado ocupado (idempotencia frente a un proceso de larga duración).
    scheduler.add_job(
        jobs.run_decision_cycle,
        "cron",
        minute=settings.decision_schedule_minutes,
        id="decision_cycle",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=50,
    )
    scheduler.add_job(
        jobs.run_outcome_resolution,
        "interval",
        seconds=settings.outcome_resolution_seconds,
        id="outcome_resolution",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=grace(settings.outcome_resolution_seconds),
    )
    return scheduler
