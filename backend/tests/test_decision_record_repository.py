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
    ResolutionStatus,
    RiskLevel,
)
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository

T0 = datetime(2026, 1, 1, tzinfo=UTC)


async def _create_market(session: AsyncSession, ticker: str = "KXBTC-TEST") -> int:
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
        external_ticker=ticker,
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
    assert record.resolution_status == ResolutionStatus.PENDING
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
        favored_side=FavoredSide.YES,
        probability_estimated=Decimal("0.65"),
    )

    resolved_at = T0 + timedelta(days=1)
    updated = await repo.attach_resolution(
        record, official_outcome=FavoredSide.NO, resolved_at=resolved_at
    )

    assert updated.resolved is True
    assert updated.official_outcome == "NO"
    assert updated.resolved_at == resolved_at
    assert updated.resolution_status == ResolutionStatus.MISS
    # La predicción original no se tocó.
    assert updated.outcome == OperationalOutcome.UP
    assert updated.probability_estimated == Decimal("0.65")


async def test_attach_resolution_marks_a_hit_when_favored_side_matches(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)
    record = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.DOWN,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_NO"],
        favored_side=FavoredSide.NO,
    )

    updated = await repo.attach_resolution(
        record, official_outcome=FavoredSide.NO, resolved_at=T0 + timedelta(days=1)
    )
    assert updated.resolution_status == ResolutionStatus.HIT


async def test_attach_resolution_marks_an_abstention_for_non_directional_outcomes(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)
    record = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )

    updated = await repo.attach_resolution(
        record, official_outcome=FavoredSide.YES, resolved_at=T0 + timedelta(days=1)
    )
    assert updated.resolution_status == ResolutionStatus.ABSTENTION


async def test_list_unresolved_for_market_excludes_already_resolved(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)

    pending = await repo.create(
        market_id=market_id,
        timestamp_decision=T0,
        outcome=OperationalOutcome.UP,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_YES"],
    )
    already_resolved = await repo.create(
        market_id=market_id,
        timestamp_decision=T0 + timedelta(minutes=1),
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )
    await repo.attach_resolution(
        already_resolved, official_outcome=FavoredSide.YES, resolved_at=T0 + timedelta(days=1)
    )

    unresolved = await repo.list_unresolved_for_market(market_id)
    assert [r.id for r in unresolved] == [pending.id]


async def test_list_history_filters_by_market_and_status(db_session: AsyncSession) -> None:
    market_a = await _create_market(db_session, ticker="KXBTC-A")
    market_b = await _create_market(db_session, ticker="KXBTC-B")
    repo = DecisionRecordRepository(db_session)

    record_a = await repo.create(
        market_id=market_a,
        timestamp_decision=T0,
        outcome=OperationalOutcome.UP,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_YES"],
        favored_side=FavoredSide.YES,
    )
    await repo.attach_resolution(
        record_a, official_outcome=FavoredSide.YES, resolved_at=T0 + timedelta(days=1)
    )
    await repo.create(
        market_id=market_b,
        timestamp_decision=T0 + timedelta(minutes=1),
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )

    only_a = await repo.list_history(market_ticker="KXBTC-A")
    assert [(r.id, m.external_ticker) for r, m in only_a] == [(record_a.id, "KXBTC-A")]

    only_hits = await repo.list_history(resolution_status=ResolutionStatus.HIT)
    assert [r.id for r, _ in only_hits] == [record_a.id]

    only_pending = await repo.list_history(resolution_status=ResolutionStatus.PENDING)
    assert record_a.id not in [r.id for r, _ in only_pending]


async def test_list_history_is_paginated_and_ordered_most_recent_first(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session)
    repo = DecisionRecordRepository(db_session)
    for minute in range(5):
        await repo.create(
            market_id=market_id,
            timestamp_decision=T0 + timedelta(minutes=minute),
            outcome=OperationalOutcome.VALIDATING,
            risk=RiskLevel.LOW,
            data_quality=DataQualityLevel.GOOD,
            reasons=["NO_CHAMPION_MODEL"],
        )

    page = await repo.list_history(limit=2, offset=0)
    assert [r.timestamp_decision for r, _ in page] == [
        T0 + timedelta(minutes=4),
        T0 + timedelta(minutes=3),
    ]

    next_page = await repo.list_history(limit=2, offset=2)
    assert [r.timestamp_decision for r, _ in next_page] == [
        T0 + timedelta(minutes=2),
        T0 + timedelta(minutes=1),
    ]
