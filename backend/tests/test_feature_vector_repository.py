from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.features.feature_vector_builder import FeatureVectorInputs, build_feature_vector
from app.features.price_series import PricePoint
from app.repositories.feature_vector_repository import FeatureVectorRepository
from app.repositories.market_repository import MarketRepository

T0 = datetime(2026, 1, 1, tzinfo=UTC)


async def _create_market(session: AsyncSession) -> int:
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
    market = await MarketRepository(session).upsert(
        external_ticker="KXBTC-TEST",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=normalized,
    )
    return market.id


async def test_record_persists_a_computed_feature_vector(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    inputs = FeatureVectorInputs(
        as_of=T0,
        market=NormalizedMarket(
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
        ),
        binance_price_points=[PricePoint(timestamp=T0, price=Decimal("99000"))],
    )
    computed = build_feature_vector(market_id, inputs)

    repo = FeatureVectorRepository(db_session)
    row = await repo.record(computed)

    assert row.id is not None
    assert row.market_id == market_id
    assert row.content_hash == computed.content_hash
    assert row.label_available is False


async def test_latest_for_market_returns_most_recent(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = FeatureVectorRepository(db_session)

    market = NormalizedMarket(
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

    older = build_feature_vector(
        market_id, FeatureVectorInputs(as_of=T0, market=market, binance_price_points=[])
    )
    newer = build_feature_vector(
        market_id,
        FeatureVectorInputs(
            as_of=T0 + timedelta(minutes=1), market=market, binance_price_points=[]
        ),
    )
    await repo.record(older)
    await repo.record(newer)

    latest = await repo.latest_for_market(market_id)
    assert latest is not None
    assert latest.timestamp_decision == newer.timestamp_decision


async def test_latest_for_market_none_when_no_vectors(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = FeatureVectorRepository(db_session)
    assert await repo.latest_for_market(market_id) is None
