from __future__ import annotations

from decimal import Decimal

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.binance_client import BinanceClient
from app.clients.binance_orderbook import DepthUpdateEvent, OrderBookSyncState
from app.ingestion.binance_ingestion_service import BinanceIngestionService
from app.repositories.binance_repository import BinanceRepository
from app.security.readonly_http_client import ReadOnlyHttpClient


def _client_with_mock(handler) -> BinanceClient:
    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(base_url="https://api.binance.com", transport=transport)
    return BinanceClient(http_client=http_client)


async def test_poll_tick_persists_book_ticker(db_session: AsyncSession) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "symbol": "BTCUSDT",
                "bidPrice": "66023.55000000",
                "bidQty": "2.98499000",
                "askPrice": "66023.56000000",
                "askQty": "2.97745000",
            },
        )

    client = _client_with_mock(handler)
    service = BinanceIngestionService(client, BinanceRepository(db_session))

    tick = await service.poll_tick()

    assert tick.bid == Decimal("66023.55000000")
    assert tick.ask == Decimal("66023.56000000")


async def test_refresh_orderbook_snapshot_synchronizes_and_persists(
    db_session: AsyncSession,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "lastUpdateId": 100,
                "bids": [["66018.37000000", "6.62772000"]],
                "asks": [["66018.38000000", "0.23534000"]],
            },
        )

    client = _client_with_mock(handler)
    service = BinanceIngestionService(client, BinanceRepository(db_session))

    snapshot = await service.refresh_orderbook_snapshot()

    assert snapshot.continuity_status == OrderBookSyncState.SYNCHRONIZED
    assert service.order_book.best_bid == (Decimal("66018.37000000"), Decimal("6.62772000"))


async def test_apply_diff_event_updates_the_local_book_after_snapshot(
    db_session: AsyncSession,
) -> None:

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"lastUpdateId": 100, "bids": [], "asks": []})

    client = _client_with_mock(handler)
    service = BinanceIngestionService(client, BinanceRepository(db_session))
    await service.refresh_orderbook_snapshot()

    state = service.apply_diff_event(
        DepthUpdateEvent(
            event_time_ms=0,
            symbol="BTCUSDT",
            first_update_id=101,
            final_update_id=101,
            bids=((Decimal("50000"), Decimal("1.0")),),
            asks=(),
        )
    )

    assert state == OrderBookSyncState.SYNCHRONIZED
    assert service.order_book.best_bid == (Decimal("50000"), Decimal("1.0"))


async def test_apply_diff_event_detects_a_gap(db_session: AsyncSession) -> None:

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"lastUpdateId": 100, "bids": [], "asks": []})

    client = _client_with_mock(handler)
    service = BinanceIngestionService(client, BinanceRepository(db_session))
    await service.refresh_orderbook_snapshot()

    state = service.apply_diff_event(
        DepthUpdateEvent(
            event_time_ms=0,
            symbol="BTCUSDT",
            first_update_id=500,
            final_update_id=505,
            bids=(),
            asks=(),
        )
    )

    assert state == OrderBookSyncState.GAP_DETECTED


async def test_refresh_candles_marks_all_but_the_last_as_final(db_session: AsyncSession) -> None:
    klines = [
        [1000 * 60_000, "1", "2", "0.5", "1.5", "10", 0, "0", 1, "0", "0", "0"],
        [1001 * 60_000, "1.5", "2.5", "1", "2", "12", 0, "0", 1, "0", "0", "0"],
        [1002 * 60_000, "2", "3", "1.5", "2.5", "14", 0, "0", 1, "0", "0", "0"],
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["limit"] == "3"
        return httpx.Response(200, json=klines)

    client = _client_with_mock(handler)
    service = BinanceIngestionService(client, BinanceRepository(db_session))

    candles = await service.refresh_candles(interval="1m", limit=3)

    assert len(candles) == 3
    assert candles[0].is_final is True
    assert candles[1].is_final is True
    assert candles[2].is_final is False  # la más reciente todavía puede cambiar
