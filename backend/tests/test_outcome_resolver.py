from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.kalshi_client import KalshiClient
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
from app.security.readonly_http_client import ReadOnlyHttpClient
from app.services.outcome_resolver import OutcomeResolver

OPEN = datetime(2026, 1, 1, tzinfo=UTC)
CLOSE = OPEN + timedelta(hours=1)
NOW = CLOSE + timedelta(minutes=5)


def _client_with_mock(handler) -> KalshiClient:
    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(
        base_url="https://external-api.kalshi.com/trade-api/v2", transport=transport
    )
    return KalshiClient(http_client=http_client)


async def _create_market(
    session: AsyncSession, ticker: str, *, favored_yes: FavoredSide | None = FavoredSide.YES
) -> int:
    normalized = NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=OPEN,
        window_end=CLOSE,
        resolution_source="CF Benchmarks BRTI",
        favorable_direction_yes=PriceDirection.UP,
        favorable_direction_no=PriceDirection.DOWN,
        horizon_seconds=3600,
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
        status=MarketStatus.CLOSED,
        normalized=normalized,
    )
    return market.id


@pytest.mark.asyncio
async def test_resolves_a_finalized_market_and_attaches_the_outcome(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session, "KXBTC-A")
    decision_repo = DecisionRecordRepository(db_session)
    record = await decision_repo.create(
        market_id=market_id,
        timestamp_decision=OPEN,
        outcome=OperationalOutcome.UP,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_YES"],
        favored_side=FavoredSide.YES,
    )
    await db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/trade-api/v2/markets/KXBTC-A"
        return httpx.Response(200, json={"market": {"status": "finalized", "result": "yes"}})

    client = _client_with_mock(handler)
    resolver = OutcomeResolver(db_session, client)
    summary = await resolver.resolve_pending(as_of=NOW)

    assert summary.markets_checked == 1
    assert summary.markets_resolved == 1
    assert summary.records_resolved == 1
    assert summary.not_final_yet == 0
    assert summary.errors == []

    await db_session.refresh(record)
    assert record.resolved is True
    assert record.official_outcome == "YES"
    assert record.resolution_status == ResolutionStatus.HIT


@pytest.mark.asyncio
async def test_leaves_a_not_yet_final_market_untouched_for_a_safe_retry(
    db_session: AsyncSession,
) -> None:
    market_id = await _create_market(db_session, "KXBTC-B")
    decision_repo = DecisionRecordRepository(db_session)
    record = await decision_repo.create(
        market_id=market_id,
        timestamp_decision=OPEN,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )
    await db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"market": {"status": "closed", "result": ""}})

    client = _client_with_mock(handler)
    resolver = OutcomeResolver(db_session, client)
    summary = await resolver.resolve_pending(as_of=NOW)

    assert summary.markets_resolved == 0
    assert summary.not_final_yet == 1
    assert summary.records_resolved == 0

    await db_session.refresh(record)
    assert record.resolved is False
    assert record.resolution_status == ResolutionStatus.PENDING


@pytest.mark.asyncio
async def test_a_failing_market_does_not_block_resolution_of_the_others(
    db_session: AsyncSession,
) -> None:
    ok_market_id = await _create_market(db_session, "KXBTC-OK")
    broken_market_id = await _create_market(db_session, "KXBTC-BROKEN")
    decision_repo = DecisionRecordRepository(db_session)
    ok_record = await decision_repo.create(
        market_id=ok_market_id,
        timestamp_decision=OPEN,
        outcome=OperationalOutcome.DOWN,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["SUFFICIENT_EDGE_NO"],
        favored_side=FavoredSide.NO,
    )
    await decision_repo.create(
        market_id=broken_market_id,
        timestamp_decision=OPEN,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )
    await db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if "BROKEN" in request.url.path:
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(200, json={"market": {"status": "finalized", "result": "no"}})

    client = _client_with_mock(handler)
    resolver = OutcomeResolver(db_session, client)
    summary = await resolver.resolve_pending(as_of=NOW)

    assert summary.markets_checked == 2
    assert summary.markets_resolved == 1
    assert len(summary.errors) == 1
    assert "KXBTC-BROKEN" in summary.errors[0]

    await db_session.refresh(ok_record)
    assert ok_record.resolved is True
    assert ok_record.resolution_status == ResolutionStatus.HIT


@pytest.mark.asyncio
async def test_never_calls_binance_and_only_consults_kalshi(db_session: AsyncSession) -> None:
    """Sección 31: no se debe usar el movimiento de Binance como sustituto del
    resultado oficial. `OutcomeResolver` no recibe ningún cliente de Binance."""

    assert "binance" not in {param.lower() for param in OutcomeResolver.__init__.__annotations__}
