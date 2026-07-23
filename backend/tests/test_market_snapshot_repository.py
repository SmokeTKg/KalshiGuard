from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import KalshiQuote, MarketSnapshotRepository

PROVIDER_TS = datetime(2026, 1, 1, tzinfo=UTC)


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


def _quote(market_id: int, **overrides: object) -> KalshiQuote:
    defaults: dict[str, object] = dict(
        market_id=market_id,
        provider_timestamp=PROVIDER_TS,
        yes_bid=Decimal("0.55"),
        yes_ask=Decimal("0.60"),
        no_bid=Decimal("0.40"),
        no_ask=Decimal("0.45"),
        yes_bid_size=Decimal("100"),
        yes_ask_size=Decimal("150"),
        last_price=Decimal("0.57"),
        volume=Decimal("1000"),
        open_interest=Decimal("500"),
    )
    defaults.update(overrides)
    return KalshiQuote(**defaults)  # type: ignore[arg-type]


async def test_record_computes_spread_and_depth(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = MarketSnapshotRepository(db_session)

    snapshot = await repo.record(_quote(market_id), received_timestamp=PROVIDER_TS)

    assert snapshot is not None
    assert snapshot.spread == Decimal("0.05")
    assert snapshot.depth == Decimal("250")


async def test_recording_the_same_quote_twice_does_not_insert_but_refreshes_freshness(
    db_session: AsyncSession,
) -> None:
    """Una cotización idéntica no inserta fila nueva (deduplicación), pero SÍ
    actualiza `received_timestamp`: volver a observar un precio que no cambió
    es una observación fresca, no una desconexión. Sin ese refresco, un
    mercado ilíquido parecía atrasado para `DataQualityService` y toda
    decisión sobre él terminaba en FALTAN DATOS (bug real encontrado en vivo)."""

    market_id = await _create_market(db_session)
    repo = MarketSnapshotRepository(db_session)
    later = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)

    first = await repo.record(_quote(market_id), received_timestamp=PROVIDER_TS)
    second = await repo.record(_quote(market_id), received_timestamp=later)

    assert first is not None
    assert second is None  # duplicado detectado por content_hash, no se insertó de nuevo

    latest = await repo.latest_for_market(market_id)
    assert latest is not None
    assert latest.received_timestamp == later


async def test_freshness_refresh_only_applies_to_the_latest_snapshot(
    db_session: AsyncSession,
) -> None:
    """Si el precio va de A a B y vuelve a A, la tercera observación inserta
    una fila nueva (el historial es append-only) en vez de retocar la fila
    antigua de A."""

    market_id = await _create_market(db_session)
    repo = MarketSnapshotRepository(db_session)

    await repo.record(_quote(market_id), received_timestamp=PROVIDER_TS)
    await repo.record(
        _quote(
            market_id,
            yes_bid=Decimal("0.56"),
            provider_timestamp=datetime(2026, 1, 1, 0, 1, tzinfo=UTC),
        ),
        received_timestamp=datetime(2026, 1, 1, 0, 1, tzinfo=UTC),
    )
    back_to_first = await repo.record(
        _quote(market_id, provider_timestamp=datetime(2026, 1, 1, 0, 2, tzinfo=UTC)),
        received_timestamp=datetime(2026, 1, 1, 0, 2, tzinfo=UTC),
    )

    assert back_to_first is not None  # fila nueva, no un retoque de la fila antigua de A


async def test_a_changed_quote_is_recorded_as_a_new_snapshot(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    repo = MarketSnapshotRepository(db_session)

    await repo.record(_quote(market_id), received_timestamp=PROVIDER_TS)
    changed = await repo.record(
        _quote(market_id, yes_bid=Decimal("0.56")), received_timestamp=PROVIDER_TS
    )

    assert changed is not None
    latest = await repo.latest_for_market(market_id)
    assert latest is not None
    assert latest.yes_bid == Decimal("0.56")
