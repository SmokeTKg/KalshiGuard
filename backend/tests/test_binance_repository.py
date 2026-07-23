from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.binance_orderbook import DepthUpdateEvent, LocalOrderBook, OrderBookSyncState
from app.models.binance_orderbook import BinanceOrderbookLevel
from app.models.candle import Candle
from app.repositories.binance_repository import BinanceRepository

NOW = datetime(2026, 1, 1, tzinfo=UTC)


async def test_record_tick(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    tick = await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=NOW,
        bid=Decimal("66023.55"),
        ask=Decimal("66023.56"),
        bid_qty=Decimal("2.98"),
        ask_qty=Decimal("2.97"),
    )
    assert tick.id is not None
    assert tick.bid == Decimal("66023.55")


async def test_record_orderbook_snapshot_persists_levels_and_mid_price(
    db_session: AsyncSession,
) -> None:
    book = LocalOrderBook("BTCUSDT")
    book.load_snapshot(
        last_update_id=100,
        bids=[(Decimal("100.00"), Decimal("1.0")), (Decimal("99.50"), Decimal("2.0"))],
        asks=[(Decimal("100.50"), Decimal("1.5")), (Decimal("101.00"), Decimal("3.0"))],
    )

    repo = BinanceRepository(db_session)
    snapshot = await repo.record_orderbook_snapshot(book, NOW)

    assert snapshot.mid_price == Decimal("100.25")
    assert snapshot.spread == Decimal("0.50")
    assert snapshot.continuity_status == OrderBookSyncState.SYNCHRONIZED

    levels = (await db_session.execute(select(BinanceOrderbookLevel))).scalars().all()
    assert len(levels) == 4
    bid_levels = sorted(
        (level for level in levels if level.side == "BID"), key=lambda level: level.level
    )
    assert bid_levels[0].price == Decimal("100.00")
    assert bid_levels[0].cumulative == Decimal("1.0")
    assert bid_levels[1].cumulative == Decimal("3.0")


async def test_record_orderbook_snapshot_marks_gap_state(db_session: AsyncSession) -> None:
    book = LocalOrderBook("BTCUSDT")
    book.load_snapshot(100, [], [])
    book.apply_event(
        DepthUpdateEvent(
            event_time_ms=0,
            symbol="BTCUSDT",
            first_update_id=105,
            final_update_id=106,
            bids=(),
            asks=(),
        )
    )
    assert book.state == OrderBookSyncState.GAP_DETECTED

    repo = BinanceRepository(db_session)
    snapshot = await repo.record_orderbook_snapshot(book, NOW)
    assert snapshot.continuity_status == OrderBookSyncState.GAP_DETECTED


_RAW_KLINE = [
    1784764200000,
    "66023.56000000",
    "66026.10000000",
    "66023.55000000",
    "66026.10000000",
    "0.99259000",
    1784764259999,
    "65535.39636680",
    370,
    "0.39626000",
    "26162.92431030",
    "0",
]


async def test_record_candle_parses_raw_kline(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    candle = await repo.record_candle(
        provider="binance", symbol="BTCUSDT", interval="1m", raw_kline=_RAW_KLINE
    )
    assert candle.open == Decimal("66023.56000000")
    assert candle.close == Decimal("66026.10000000")
    assert candle.trade_count == 370
    assert candle.open_time.year == 2026
    assert candle.is_final is True


async def test_record_candle_is_idempotent_by_open_time(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    first = await repo.record_candle(
        provider="binance", symbol="BTCUSDT", interval="1m", raw_kline=_RAW_KLINE, is_final=False
    )

    updated_kline = list(_RAW_KLINE)
    updated_kline[2] = "66030.00000000"  # el máximo sube mientras la vela sigue abierta
    second = await repo.record_candle(
        provider="binance", symbol="BTCUSDT", interval="1m", raw_kline=updated_kline, is_final=True
    )

    assert first.id == second.id
    assert second.high == Decimal("66030.00000000")
    assert second.is_final is True

    all_candles = (await db_session.execute(select(Candle))).scalars().all()
    assert len(all_candles) == 1


async def test_list_recent_candles_respects_before_cutoff(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    older_kline = list(_RAW_KLINE)
    older_kline[0] = 1784764200000 - 60_000  # una vela anterior
    await repo.record_candle(
        provider="binance", symbol="BTCUSDT", interval="1m", raw_kline=older_kline
    )
    await repo.record_candle(
        provider="binance", symbol="BTCUSDT", interval="1m", raw_kline=_RAW_KLINE
    )

    cutoff = datetime.fromtimestamp(1784764200000 / 1000, tz=UTC)
    candles = await repo.list_recent_candles(
        provider="binance", symbol="BTCUSDT", interval="1m", before=cutoff
    )
    assert len(candles) == 2

    strict_cutoff = cutoff - timedelta(seconds=1)
    older_only = await repo.list_recent_candles(
        provider="binance", symbol="BTCUSDT", interval="1m", before=strict_cutoff
    )
    assert len(older_only) == 1


async def test_list_recent_ticks_respects_before_cutoff(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    await repo.record_tick(
        symbol="BTCUSDT", received_timestamp=NOW, bid=Decimal("1"), ask=Decimal("2")
    )
    later = NOW + timedelta(seconds=10)
    await repo.record_tick(
        symbol="BTCUSDT", received_timestamp=later, bid=Decimal("3"), ask=Decimal("4")
    )

    ticks = await repo.list_recent_ticks(symbol="BTCUSDT", before=NOW)
    assert len(ticks) == 1
    assert ticks[0].bid == Decimal("1")
