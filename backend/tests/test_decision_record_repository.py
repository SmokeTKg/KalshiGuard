from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import NormalizedMarket
from app.domain.enums import (
    Comparator,
    DataQualityLevel,
    EventType,
    FavoredSide,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
    PriceDirection,
    RiskLevel,
)
from app.repositories.decision_record_repository import DecisionRecordRepository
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


async def test_create_persists_a_decision(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)

    record = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.UP,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_YES"],
        direction=PriceDirection.UP,
        favored_side=FavoredSide.YES,
        probability_estimated=Decimal("0.65"),
        probability_market=Decimal("0.55"),
        edge_points=Decimal("5.0"),
    )

    assert record.id is not None
    assert record.outcome == OperationalOutcome.UP
    assert record.resolved is False
    assert record.reasons == ["SUFFICIENT_EDGE_YES"]


async def test_creating_twice_never_overwrites_the_first_record(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)

    first = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )
    second = await repo.create(
        market_id=market_id,
        timestamp_decision=T0 + timedelta(minutes=1),
        outcome=OperationalOutcome.NO_TRADE,
        risk=RiskLevel.MEDIUM,
        data_quality=DataQualityLevel.ACCEPTABLE,
        reasons=["INSUFFICIENT_EDGE"],
    )

    assert first.id != second.id
    history = await repo.history_for_market(market_id)
    assert len(history) == 2
    # El registro más viejo conserva su outcome original, sin sobrescribirse.
    assert {h.outcome for h in history} == {
        OperationalOutcome.VALIDATING,
        OperationalOutcome.NO_TRADE,
    }


async def test_latest_for_market_returns_the_most_recent(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)

    await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )
    await repo.create(
        market_id=market_id,
        timestamp_decision=T0 + timedelta(minutes=1),
        outcome=OperationalOutcome.NO_TRADE,
        risk=RiskLevel.MEDIUM,
        data_quality=DataQualityLevel.ACCEPTABLE,
        reasons=["INSUFFICIENT_EDGE"],
    )

    latest = await repo.latest_for_market(market_id)
    assert latest is not None
    assert latest.outcome == OperationalOutcome.NO_TRADE


async def test_attach_resolution_never_changes_the_original_prediction(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)
    record = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.UP,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_YES"],
        probability_estimated=Decimal("0.65"),
    )

    resolved_at = T0 + timedelta(days=1)
    updated = await repo.attach_resolution(record, official_outcome="no", resolved_at=resolved_at)

    assert updated.resolved is True
    assert updated.official_outcome == "no"
    assert updated.resolved_at == resolved_at
    # La predicción original no se tocó.
    assert updated.outcome == OperationalOutcome.UP
    assert updated.probability_estimated == Decimal("0.65")


async def test_list_unresolved_past_close(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)

    old_record = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.UP,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_YES"],
    )
    await repo.create(
        market_id=market_id,
        timestamp_decision=T0 + timedelta(days=10),
        outcome=OperationalOutcome.NO_TRADE,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["INSUFFICIENT_EDGE"],
    )

    unresolved = await repo.list_unresolved_past_close(before=T0 + timedelta(days=1))
    assert len(unresolved) == 1
    assert unresolved[0].id == old_record.id
