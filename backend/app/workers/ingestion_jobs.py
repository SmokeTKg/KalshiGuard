"""Tareas periódicas de ingesta (sección 43): cada método abre su propia sesión
de base de datos, hace su trabajo, y la cierra — ninguna tarea mantiene una
sesión abierta entre ejecuciones. Cada tarea es idempotente por diseño (los
repositorios subyacentes ya lo garantizan) y registra su resultado en
`AuditEvent` para poder diagnosticar fallos parciales sin bloquear la API.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.clients.binance_client import BinanceClient
from app.clients.kalshi_client import KalshiClient
from app.config import Settings
from app.domain.enums import DriftSeverity
from app.ingestion.binance_ingestion_service import BinanceIngestionService
from app.ingestion.kalshi_snapshot_service import KalshiSnapshotService
from app.ingestion.market_discovery_service import MarketDiscoveryService
from app.ml.champion_model import load_champion_model
from app.repositories.audit_repository import AuditRepository
from app.repositories.binance_repository import BinanceRepository
from app.repositories.drift_event_repository import DriftEventRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import MarketSnapshotRepository
from app.services.decision_orchestrator import DecisionOrchestrator
from app.services.drift_detection_service import DriftDetectionService
from app.services.outcome_resolver import OutcomeResolver

logger = structlog.get_logger(__name__)

JobBody = Callable[[AsyncSession], Awaitable[dict[str, Any]]]


class IngestionJobs:
    """Fábrica de tareas periódicas; cada `run_*` es segura de invocar repetidamente
    y de ejecutar de forma concurrente con las demás (usan sesiones separadas)."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings

    async def run_market_discovery(self) -> None:
        await self._run_job("market_discovery", self._market_discovery_body)

    async def run_kalshi_snapshots(self) -> None:
        await self._run_job("kalshi_snapshots", self._kalshi_snapshots_body)

    async def run_binance_tick(self) -> None:
        await self._run_job("binance_tick", self._binance_tick_body)

    async def run_binance_orderbook_refresh(self) -> None:
        await self._run_job("binance_orderbook_refresh", self._binance_orderbook_body)

    async def run_binance_candles(self) -> None:
        await self._run_job("binance_candles", self._binance_candles_body)

    async def run_decision_cycle(self) -> None:
        await self._run_job("decision_cycle", self._decision_cycle_body)

    async def run_outcome_resolution(self) -> None:
        await self._run_job("outcome_resolution", self._outcome_resolution_body)

    async def _run_job(self, name: str, body: JobBody) -> None:
        started = datetime.now(UTC)
        try:
            async with self._session_factory() as session:
                context = await body(session)
                await AuditRepository(session).record(
                    component=f"ingestion.{name}", action="run", result="ok", context=context
                )
                await session.commit()
        except Exception as exc:  # noqa: BLE001 — se registra y no se propaga: no debe tumbar el scheduler
            logger.error("tarea_de_ingesta_fallo", tarea=name, error=str(exc))
            async with self._session_factory() as audit_session:
                await AuditRepository(audit_session).record(
                    component=f"ingestion.{name}",
                    action="run",
                    result="error",
                    context={"error": str(exc), "started_at": started.isoformat()},
                )
                await audit_session.commit()

    async def _market_discovery_body(self, session: AsyncSession) -> dict[str, Any]:
        async with KalshiClient(base_url=self._settings.kalshi_base_url) as client:
            service = MarketDiscoveryService(client, MarketRepository(session))
            markets = await service.discover_and_store(status="open")
        return {"markets_stored": len(markets)}

    async def _kalshi_snapshots_body(self, session: AsyncSession) -> dict[str, Any]:
        """Confirma (`commit`) después de cada mercado, no una sola vez al final.

        Se detectó en vivo contra producción que, con ~200 mercados reales,
        mantener una única transacción de escritura abierta durante toda la
        secuencia de llamadas de red bloqueaba a otras tareas de escritura
        concurrentes (SQLite solo permite un escritor a la vez): `binance_tick`
        empezaba a saltarse ejecuciones ("maximum number of running instances
        reached") mientras este trabajo seguía en curso. Confirmar por mercado
        libera el bloqueo de escritura entre cada llamada de red."""

        market_repository = MarketRepository(session)
        snapshot_repository = MarketSnapshotRepository(session)
        markets = await market_repository.list_open_compatible()
        stored = 0
        async with KalshiClient(base_url=self._settings.kalshi_base_url) as client:
            service = KalshiSnapshotService(client, snapshot_repository)
            for market in markets:
                if await service.refresh_market(market) is not None:
                    stored += 1
                await session.commit()
        return {"markets_checked": len(markets), "snapshots_stored": stored}

    async def _binance_tick_body(self, session: AsyncSession) -> dict[str, Any]:
        async with BinanceClient(base_url=self._settings.binance_base_url) as client:
            service = BinanceIngestionService(client, BinanceRepository(session))
            tick = await service.poll_tick()
        return {"symbol": tick.symbol, "bid": str(tick.bid), "ask": str(tick.ask)}

    async def _binance_orderbook_body(self, session: AsyncSession) -> dict[str, Any]:
        async with BinanceClient(base_url=self._settings.binance_base_url) as client:
            service = BinanceIngestionService(client, BinanceRepository(session))
            snapshot = await service.refresh_orderbook_snapshot()
        return {"symbol": snapshot.symbol, "continuity_status": snapshot.continuity_status.value}

    async def _binance_candles_body(self, session: AsyncSession) -> dict[str, Any]:
        async with BinanceClient(base_url=self._settings.binance_base_url) as client:
            service = BinanceIngestionService(client, BinanceRepository(session))
            candles = await service.refresh_candles()
        return {"candles_stored": len(candles)}

    async def _outcome_resolution_body(self, session: AsyncSession) -> dict[str, Any]:
        async with KalshiClient(base_url=self._settings.kalshi_base_url) as client:
            resolver = OutcomeResolver(session, client)
            summary = await resolver.resolve_pending()
        return {
            "markets_checked": summary.markets_checked,
            "markets_resolved": summary.markets_resolved,
            "records_resolved": summary.records_resolved,
            "not_final_yet": summary.not_final_yet,
            "errors": summary.errors,
        }

    async def _decision_cycle_body(self, session: AsyncSession) -> dict[str, Any]:
        """Confirma por mercado, no una sola vez al final (misma razón que
        `_kalshi_snapshots_body`: evita mantener una transacción de escritura
        larga cuando hay muchos mercados abiertos)."""

        as_of = datetime.now(UTC)
        market_repository = MarketRepository(session)
        markets = await market_repository.list_open_compatible(as_of=as_of)
        model = await load_champion_model(
            session, model_directory=self._settings.model_directory, settings=self._settings
        )
        drift = await DriftDetectionService(session, self._settings).assess(as_of)
        drift_repo = DriftEventRepository(session)
        for signal in drift.signals:
            if signal.severity != DriftSeverity.NONE:
                await drift_repo.record(
                    detected_at=as_of,
                    signal=signal.name,
                    severity=signal.severity,
                    message=signal.message,
                    context=signal.context,
                )
        await session.commit()

        orchestrator = DecisionOrchestrator(
            session, self._settings, model=model, drift_severity=drift.overall_severity
        )
        processed = 0
        for market in markets:
            await orchestrator.run_for_market(market)
            processed += 1
            await session.commit()
        return {"markets_processed": processed, "drift_severity": drift.overall_severity.value}
