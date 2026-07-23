from __future__ import annotations

from decimal import Decimal

import httpx
import pytest

from app.clients.binance_client import BinanceClient
from app.security.readonly_http_client import ReadOnlyHttpClient


def _client_with_mock(handler) -> BinanceClient:
    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(base_url="https://api.binance.com", transport=transport)
    return BinanceClient(http_client=http_client)


@pytest.mark.asyncio
async def test_get_book_ticker_parses_decimals() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v3/ticker/bookTicker"
        assert request.url.params["symbol"] == "BTCUSDT"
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
    result = await client.get_book_ticker("BTCUSDT")
    assert result["bid_price"] == Decimal("66023.55000000")
    assert result["ask_price"] == Decimal("66023.56000000")


@pytest.mark.asyncio
async def test_get_order_book_snapshot_returns_raw_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v3/depth"
        assert request.url.params["limit"] == "5"
        return httpx.Response(
            200,
            json={
                "lastUpdateId": 97756491207,
                "bids": [["66018.37000000", "6.62772000"]],
                "asks": [["66018.38000000", "0.23534000"]],
            },
        )

    client = _client_with_mock(handler)
    snapshot = await client.get_order_book_snapshot("BTCUSDT", limit=5)
    assert snapshot["lastUpdateId"] == 97756491207
    assert snapshot["bids"][0][0] == "66018.37000000"


@pytest.mark.asyncio
async def test_get_klines_returns_raw_list() -> None:
    raw_kline = [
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

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v3/klines"
        assert request.url.params["interval"] == "1m"
        return httpx.Response(200, json=[raw_kline])

    client = _client_with_mock(handler)
    klines = await client.get_klines("BTCUSDT", interval="1m", limit=2)
    assert klines == [raw_kline]


@pytest.mark.asyncio
async def test_error_response_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"code": -1003, "msg": "Too many requests"})

    client = _client_with_mock(handler)
    with pytest.raises(httpx.HTTPStatusError):
        await client.get_book_ticker("BTCUSDT")
