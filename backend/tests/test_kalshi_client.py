from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.clients.kalshi_client import KalshiClient
from app.security.readonly_http_client import ReadOnlyHttpClient

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _client_with_mock(handler) -> KalshiClient:
    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(
        base_url="https://external-api.kalshi.com/trade-api/v2", transport=transport
    )
    return KalshiClient(http_client=http_client)


@pytest.mark.asyncio
async def test_list_markets_sends_no_auth_headers_and_parses_response() -> None:
    fixture = json.loads((FIXTURES_DIR / "kalshi_markets_open.json").read_text(encoding="utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/trade-api/v2/markets"
        assert request.url.params["series_ticker"] == "KXBTC"
        assert request.url.params["status"] == "open"
        # Sección 4.1: nunca se agregan credenciales de trading a solicitudes públicas.
        assert "KALSHI-ACCESS-KEY" not in request.headers
        return httpx.Response(200, json=fixture)

    client = _client_with_mock(handler)
    result = await client.list_markets(series_ticker="KXBTC", status="open", limit=3)
    assert len(result["markets"]) == 3
    assert result["cursor"] == fixture["cursor"]


@pytest.mark.asyncio
async def test_get_market_unwraps_market_key() -> None:
    fixture = json.loads((FIXTURES_DIR / "kalshi_markets_open.json").read_text(encoding="utf-8"))
    single_market = fixture["markets"][0]

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/trade-api/v2/markets/KXBTC-26JUL2317-T75249.99"
        return httpx.Response(200, json={"market": single_market})

    client = _client_with_mock(handler)
    market = await client.get_market("KXBTC-26JUL2317-T75249.99")
    assert market["ticker"] == "KXBTC-26JUL2317-T75249.99"
    assert market["strike_type"] == "greater"


@pytest.mark.asyncio
async def test_get_candlesticks_builds_expected_path_and_params() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        expected_path = "/trade-api/v2/series/KXBTC/markets/KXBTC-26JUL2317-T75249.99/candlesticks"
        assert request.url.path == expected_path
        assert request.url.params["period_interval"] == "60"
        return httpx.Response(200, json={"candlesticks": []})

    client = _client_with_mock(handler)
    result = await client.get_candlesticks(
        series_ticker="KXBTC",
        ticker="KXBTC-26JUL2317-T75249.99",
        start_ts=1_000_000,
        end_ts=1_003_600,
        period_interval=60,
    )
    assert result == {"candlesticks": []}


@pytest.mark.asyncio
async def test_error_response_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "not found"})

    client = _client_with_mock(handler)
    with pytest.raises(httpx.HTTPStatusError):
        await client.get_market("DOES-NOT-EXIST")
