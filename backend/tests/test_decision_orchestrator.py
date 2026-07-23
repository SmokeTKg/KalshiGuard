"""Prueba de integración: `DecisionOrchestrator` une dominio (fase 2),
variables (fase 5), calidad (fase 4) y el motor de decisión (fase 6) sobre
datos persistidos reales (no mocks de red — solo la base de datos, como en
producción)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain.entities import NormalizedMarket
from app.domain.enums import (
    Comparator,
    EventType,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
)
from app.repositories.binance_repository import BinanceRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import KalshiQuote, MarketSnapshotRepository
from app.services.decision_orchestrator import DecisionOrchestrator, normalized_market_from_row

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


async def _create_market(session: AsyncSession, **overrides: object) -> int:
    defaults: dict[str, object] = dict(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=NOW - timedelta(hours=1),
        window_end=NOW + timedelta(hours=1),
        resolution_source="CF Benchmarks BRTI",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=7200,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    defaults.update(overrides)
    normalized = NormalizedMarket(**defaults)  # type: ignore[arg-type]
    market = await MarketRepository(session).upsert(
        external_ticker="KXBTC-TEST",
        series_ticker="KXBTC",
        title="¿Bitcoin estará por encima de $100,000?",
        subtitle="$100,000 or above",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=normalized,
    )
    return market.id


async def test_no_data_at_all_is_missing_data(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    orchestrator = DecisionOrchestrator(db_session, _settings())
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.market_id == market_id
    assert result.record.outcome == OperationalOutcome.MISSING_DATA


async def test_with_fresh_data_but_no_model_is_validating(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    await MarketSnapshotRepository(db_session).record(
        KalshiQuote(
            market_id=market_id,
            provider_timestamp=NOW,
            yes_bid=Decimal("0.55"),
            yes_ask=Decimal("0.60"),
            no_bid=Decimal("0.40"),
            no_ask=Decimal("0.45"),
            yes_bid_size=Decimal("100"),
            yes_ask_size=Decimal("100"),
            last_price=Decimal("0.57"),
            volume=Decimal("1000"),
            open_interest=Decimal("500"),
        ),
        received_timestamp=NOW,
    )
    await BinanceRepository(db_session).record_tick(
        symbol="BTCUSDT",
        received_timestamp=NOW,
        bid=Decimal("99000"),
        ask=Decimal("99001"),
    )

    orchestrator = DecisionOrchestrator(
        db_session,
        _settings(stale_kalshi_seconds=60, stale_binance_seconds=60, min_market_depth=10),
    )
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.outcome == OperationalOutcome.VALIDATING
    assert result.record.reasons == ["NO_CHAMPION_MODEL"]
    assert result.record.probability_market == Decimal("0.575")


async def test_decision_records_accumulate_without_overwriting(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    orchestrator = DecisionOrchestrator(db_session, _settings())
    first = await orchestrator.run_for_market(market, as_of=NOW)
    second = await orchestrator.run_for_market(market, as_of=NOW + timedelta(minutes=1))

    assert first.record.id != second.record.id
    assert first.record.market_id == second.record.market_id == market_id


def test_normalized_market_from_row_recomputes_favorable_directions() -> None:
    from app.models.market import Market

    row = Market(
        id=1,
        provider="kalshi",
        external_ticker="X",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        asset="BTC",
        open_time=NOW,
        close_time=NOW + timedelta(hours=1),
        resolution_source="Kalshi",
        threshold=Decimal("100000"),
        threshold_high=None,
        comparator=Comparator.GREATER_THAN,
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    normalized = normalized_market_from_row(row)
    assert normalized.favorable_direction_yes is not None
    assert normalized.horizon_seconds == 3600
