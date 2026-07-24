"""Pruebas de `GET /kalshi/resumen` (`app/api/kalshi.py`): expone cotizaciones
ya persistidas por la ingesta, con `None`/`disponible: False` honesto para lo
que no existe todavía — nunca inventa un valor."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.kalshi import get_kalshi_summary
from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import KalshiQuote, MarketSnapshotRepository


async def _create_market(
    session: AsyncSession, *, close_time: datetime | None = None, ticker: str = "KXBTC-TEST"
) -> int:
    normalized = NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=None,
        window_end=close_time,
        resolution_source="Kalshi",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    market = await MarketRepository(session).upsert(
        external_ticker=ticker,
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=normalized,
    )
    if close_time is not None:
        market.close_time = close_time
        await session.flush()
    return market.id


async def test_no_open_market_returns_disponible_false(db_session: AsyncSession) -> None:
    resumen = await get_kalshi_summary(market_id=None, session=db_session)

    assert resumen == {"disponible": False}


async def test_market_without_snapshot_yet_is_honest(db_session: AsyncSession) -> None:
    await _create_market(db_session)

    resumen = await get_kalshi_summary(market_id=None, session=db_session)

    assert resumen["disponible"] is False
    assert resumen["mercado_id"] == "KXBTC-TEST"
    assert resumen["estado"] == "ABIERTO"


async def test_snapshot_exposes_real_persisted_fields(db_session: AsyncSession) -> None:
    cierre = datetime.now(UTC) + timedelta(minutes=30)
    market_id = await _create_market(db_session, close_time=cierre)
    now = datetime.now(UTC)
    quote = KalshiQuote(
        market_id=market_id,
        provider_timestamp=now,
        yes_bid=Decimal("0.55"),
        yes_ask=Decimal("0.60"),
        no_bid=Decimal("0.40"),
        no_ask=Decimal("0.45"),
        yes_bid_size=Decimal("100"),
        yes_ask_size=Decimal("150"),
        last_price=Decimal("0.57"),
        volume=Decimal("1000"),
        open_interest=Decimal("500"),
        raw_payload={"liquidity_dollars": "250.75"},
    )
    await MarketSnapshotRepository(db_session).record(quote, received_timestamp=now)

    resumen = await get_kalshi_summary(market_id=None, session=db_session)

    assert resumen["disponible"] is True
    assert resumen["precio_yes"] == 0.57
    assert resumen["precio_no"] == 0.43  # complementario: 1 - 0.57, no un dato aparte
    assert resumen["mejor_compra"] == 0.55
    assert resumen["mejor_venta"] == 0.6
    assert resumen["diferencial"] == 0.05
    assert resumen["volumen"] == 1000.0
    assert resumen["liquidez"] == 250.75
    assert resumen["actualizado_en"] is not None
    assert 1750 <= resumen["tiempo_restante_segundos"] <= 1800


async def test_liquidity_missing_from_raw_payload_is_honestly_null(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session)
    now = datetime.now(UTC)
    quote = KalshiQuote(
        market_id=market_id,
        provider_timestamp=now,
        yes_bid=Decimal("0.55"),
        yes_ask=Decimal("0.60"),
        no_bid=Decimal("0.40"),
        no_ask=Decimal("0.45"),
        yes_bid_size=Decimal("100"),
        yes_ask_size=Decimal("150"),
        last_price=None,
        volume=Decimal("0"),
        open_interest=Decimal("0"),
        raw_payload=None,
    )
    await MarketSnapshotRepository(db_session).record(quote, received_timestamp=now)

    resumen = await get_kalshi_summary(market_id=None, session=db_session)

    assert resumen["precio_yes"] is None
    assert resumen["precio_no"] is None  # nunca se deriva de un precio ausente
    assert resumen["liquidez"] is None
