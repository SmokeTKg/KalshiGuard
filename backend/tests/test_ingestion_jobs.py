"""Prueba el comportamiento de auditoría de `IngestionJobs._run_job` (sección 43:
"Registrar inicio y final", "Manejar fallos parciales", "No bloquear la API")
sin llamar a proveedores externos reales."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.models.audit_event import AuditEvent
from app.models.market_snapshot import MarketSnapshot
from app.repositories.market_repository import MarketRepository
from app.workers.ingestion_jobs import IngestionJobs


def _jobs(session_factory: async_sessionmaker[AsyncSession]) -> IngestionJobs:
    return IngestionJobs(
        session_factory=session_factory,
        kalshi_base_url="https://external-api.kalshi.com/trade-api/v2",
        binance_base_url="https://api.binance.com",
    )


async def test_run_job_records_success_audit_event(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    jobs = _jobs(db_session_factory)

    async def fake_body(session: AsyncSession) -> dict:
        return {"ok": True}

    await jobs._run_job("fake_success", fake_body)

    async with db_session_factory() as session:
        events = (await session.execute(select(AuditEvent))).scalars().all()
    assert len(events) == 1
    assert events[0].component == "ingestion.fake_success"
    assert events[0].result == "ok"
    assert events[0].context == {"ok": True}


async def test_run_job_records_failure_audit_event_and_does_not_raise(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    jobs = _jobs(db_session_factory)

    async def failing_body(session: AsyncSession) -> dict:
        raise RuntimeError("proveedor externo no disponible")

    await jobs._run_job("fake_failure", failing_body)  # no debe propagar la excepción

    async with db_session_factory() as session:
        events = (await session.execute(select(AuditEvent))).scalars().all()
    assert len(events) == 1
    assert events[0].result == "error"
    assert "proveedor externo no disponible" in events[0].context["error"]


class _FakeKalshiClient:
    """Sustituye a `KalshiClient` en la prueba: `get_market` devuelve una
    respuesta preparada o lanza la excepción asociada a ese ticker."""

    def __init__(self, responses: dict[str, object]) -> None:
        self._responses = responses

    async def __aenter__(self) -> _FakeKalshiClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def get_market(self, ticker: str) -> dict:
        result = self._responses[ticker]
        if isinstance(result, Exception):
            raise result
        return result  # type: ignore[return-value]


async def test_kalshi_snapshots_body_commits_incrementally(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Regresión: se detectó en vivo contra producción que una sola transacción
    de escritura abarcando ~200 llamadas de red secuenciales bloqueaba a otras
    tareas concurrentes (sección 43). Este mercado B falla; el mercado A, que
    se procesó antes, debe seguir persistido pese a que el trabajo completo
    termine lanzando una excepción."""

    normalized = NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=None,
        window_end=None,
        resolution_source="Kalshi",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )

    async with db_session_factory() as seed_session:
        repo = MarketRepository(seed_session)
        market_a = await repo.upsert(
            external_ticker="A",
            series_ticker="KXBTC",
            title="t",
            subtitle="s",
            rules_text="r",
            status=MarketStatus.OPEN,
            normalized=normalized,
        )
        await repo.upsert(
            external_ticker="B",
            series_ticker="KXBTC",
            title="t",
            subtitle="s",
            rules_text="r",
            status=MarketStatus.OPEN,
            normalized=normalized,
        )
        await seed_session.commit()
        market_a_id = market_a.id

    raw_quote = {
        "yes_bid_dollars": "0.50",
        "yes_ask_dollars": "0.55",
        "no_bid_dollars": "0.45",
        "no_ask_dollars": "0.50",
        "yes_bid_size_fp": "10",
        "yes_ask_size_fp": "10",
        "last_price_dollars": "0.52",
        "volume_fp": "100",
        "open_interest_fp": "50",
        "updated_time": datetime.now(UTC).isoformat(),
    }
    fake_client = _FakeKalshiClient({"A": raw_quote, "B": RuntimeError("kalshi no responde")})

    jobs = _jobs(db_session_factory)

    async with db_session_factory() as session:
        with patch("app.workers.ingestion_jobs.KalshiClient", return_value=fake_client):
            with pytest.raises(RuntimeError):
                await jobs._kalshi_snapshots_body(session)

    async with db_session_factory() as check_session:
        snapshots = (await check_session.execute(select(MarketSnapshot))).scalars().all()
    assert len(snapshots) == 1
    assert snapshots[0].market_id == market_a_id
