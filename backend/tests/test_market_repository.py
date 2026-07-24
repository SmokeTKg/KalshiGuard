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

OPEN = datetime(2026, 1, 1, tzinfo=UTC)
CLOSE = OPEN + timedelta(hours=6)


def _normalized(**overrides: object) -> NormalizedMarket:
    defaults: dict[str, object] = dict(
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
        horizon_seconds=21600,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=0.85,
    )
    defaults.update(overrides)
    return NormalizedMarket(**defaults)  # type: ignore[arg-type]


async def test_upsert_creates_a_new_market(db_session: AsyncSession) -> None:
    repo = MarketRepository(db_session)
    market = await repo.upsert(
        external_ticker="KXBTC-26JUL2317-T100000",
        series_ticker="KXBTC",
        title="Bitcoin price range on Jul 23, 2026?",
        subtitle="$100,000 or above",
        rules_text="If BTC is above 100000...",
        status=MarketStatus.OPEN,
        normalized=_normalized(),
    )
    assert market.id is not None
    assert market.event_type == EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
    assert market.threshold == Decimal("100000")


async def test_upsert_is_idempotent_by_ticker(db_session: AsyncSession) -> None:
    repo = MarketRepository(db_session)
    first = await repo.upsert(
        external_ticker="KXBTC-26JUL2317-T100000",
        series_ticker="KXBTC",
        title="Title A",
        subtitle="Sub A",
        rules_text="Rules A",
        status=MarketStatus.OPEN,
        normalized=_normalized(),
    )
    second = await repo.upsert(
        external_ticker="KXBTC-26JUL2317-T100000",
        series_ticker="KXBTC",
        title="Title B (actualizado)",
        subtitle="Sub A",
        rules_text="Rules A",
        status=MarketStatus.CLOSED,
        normalized=_normalized(
            compatibility=MarketCompatibility.INCOMPATIBLE, incompatibility_reason="x"
        ),
    )
    assert first.id == second.id
    assert second.title == "Title B (actualizado)"
    assert second.status == MarketStatus.CLOSED
    assert second.compatibility == MarketCompatibility.INCOMPATIBLE


async def test_get_by_ticker_returns_none_when_missing(db_session: AsyncSession) -> None:
    repo = MarketRepository(db_session)
    assert await repo.get_by_ticker("DOES-NOT-EXIST") is None


async def test_list_open_compatible_filters_by_status(db_session: AsyncSession) -> None:
    repo = MarketRepository(db_session)
    await repo.upsert(
        external_ticker="OPEN-1",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=_normalized(),
    )
    await repo.upsert(
        external_ticker="CLOSED-1",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.CLOSED,
        normalized=_normalized(),
    )

    open_markets = await repo.list_open_compatible(as_of=OPEN + timedelta(hours=1))
    tickers = {m.external_ticker for m in open_markets}
    assert tickers == {"OPEN-1"}


async def test_list_open_compatible_excludes_markets_past_their_close_time(
    db_session: AsyncSession,
) -> None:
    """Un mercado cuyo `status` nunca se actualizó a CERRADO/RESUELTO (p. ej.
    mientras `OutcomeResolver` todavía espera el resultado final de Kalshi) no
    debe seguir evaluándose para siempre solo porque la columna `status`
    quedó desactualizada — la causa real de que el historial acumulara miles
    de filas sobre mercados ya inertes."""

    repo = MarketRepository(db_session)
    await repo.upsert(
        external_ticker="STILL-OPEN",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=_normalized(),
    )
    await repo.upsert(
        external_ticker="STALE-STATUS",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,  # status nunca actualizado, pero ya cerró
        normalized=_normalized(window_end=OPEN - timedelta(hours=1)),
    )

    open_markets = await repo.list_open_compatible(as_of=OPEN + timedelta(hours=1))
    tickers = {m.external_ticker for m in open_markets}
    assert tickers == {"STILL-OPEN"}


async def test_incompatible_market_persists_reason_and_null_thresholds(
    db_session: AsyncSession,
) -> None:
    repo = MarketRepository(db_session)
    normalized = NormalizedMarket(
        asset="UNKNOWN",
        event_type=EventType.UNKNOWN_FORMAT,
        comparator=None,
        threshold=None,
        threshold_high=None,
        window_start=None,
        window_end=None,
        resolution_source="",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.INCOMPATIBLE,
        incompatibility_reason="El activo no es Bitcoin.",
        interpretation_confidence=0.0,
    )
    market = await repo.upsert(
        external_ticker="ETH-MARKET",
        series_ticker="KXETH",
        title="Ethereum market",
        subtitle="",
        rules_text="",
        status=MarketStatus.OPEN,
        normalized=normalized,
    )
    assert market.compatibility == MarketCompatibility.INCOMPATIBLE
    assert market.threshold is None
    assert market.incompatibility_reason == "El activo no es Bitcoin."


async def test_list_closed_with_unresolved_decisions(db_session: AsyncSession) -> None:
    market_repo = MarketRepository(db_session)
    decision_repo = DecisionRecordRepository(db_session)

    closed_unresolved = await market_repo.upsert(
        external_ticker="KXBTC-CLOSED-UNRESOLVED",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.CLOSED,
        normalized=_normalized(),
    )
    closed_resolved = await market_repo.upsert(
        external_ticker="KXBTC-CLOSED-RESOLVED",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.RESOLVED,
        normalized=_normalized(),
    )
    still_open = await market_repo.upsert(
        external_ticker="KXBTC-OPEN",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=_normalized(window_start=OPEN, window_end=CLOSE + timedelta(days=365)),
    )

    await decision_repo.create(
        market_id=closed_unresolved.id,
        timestamp_decision=CLOSE,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )
    resolved_record = await decision_repo.create(
        market_id=closed_resolved.id,
        timestamp_decision=CLOSE,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )

    await decision_repo.attach_resolution(
        resolved_record,
        official_outcome=FavoredSide.YES,
        resolved_at=CLOSE + timedelta(hours=1),
    )
    await decision_repo.create(
        market_id=still_open.id,
        timestamp_decision=OPEN,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=["NO_CHAMPION_MODEL"],
    )

    candidates = await market_repo.list_closed_with_unresolved_decisions(
        before=CLOSE + timedelta(days=1)
    )
    assert [m.id for m in candidates] == [closed_unresolved.id]
