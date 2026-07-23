"""Pruebas de `DatasetBuilder` (fase 8) contra las APIs simuladas de Kalshi y
Binance (`httpx.MockTransport`), con la forma real de respuesta verificada
contra producción el 2026-07-22 (ver docstrings de `app/ml/dataset.py`)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.clients.binance_client import BinanceClient
from app.clients.kalshi_client import KalshiClient
from app.ml.dataset import DatasetBuilder
from app.security.readonly_http_client import ReadOnlyHttpClient

CLOSE_TIME = datetime(2026, 7, 23, 4, 0, tzinfo=UTC)
OPEN_TIME = CLOSE_TIME - timedelta(hours=1)


def _market(ticker: str, *, result: str = "no") -> dict:
    return {
        "ticker": ticker,
        "event_ticker": "KXBTC-26JUL2300",
        "series_ticker": "KXBTC",
        "title": "Bitcoin price range on Jul 23, 2026?",
        "subtitle": "$75,300 or above",
        "yes_sub_title": "$75,300 or above",
        "rules_primary": (
            "If the simple average of the sixty seconds of CF Benchmarks' Bitcoin "
            "Real-Time Index (BRTI) before 11 PM EDT is above 75299.99 at 11 PM EDT "
            "on Jul 22, 2026, then the market resolves to Yes."
        ),
        "rules_secondary": "CF Benchmarks Real Time Index (BRTI).",
        "open_time": OPEN_TIME.isoformat().replace("+00:00", "Z"),
        "close_time": CLOSE_TIME.isoformat().replace("+00:00", "Z"),
        "strike_type": "greater",
        "floor_strike": 75299.99,
        "status": "finalized",
        "result": result,
    }


def _kalshi_candlesticks(count: int, *, yes_bid: str = "0.4000", yes_ask: str = "0.4500") -> dict:
    start = int(OPEN_TIME.timestamp())
    return {
        "ticker": "KXBTC-26JUL2300-T75299.99",
        "candlesticks": [
            {
                "end_period_ts": start + i * 60,
                "yes_bid": {"close_dollars": yes_bid},
                "yes_ask": {"close_dollars": yes_ask},
            }
            for i in range(count)
        ],
    }


def _binance_klines(count: int, start_ms: int) -> list[list]:
    return [
        [
            start_ms + i * 60_000,
            "65000.0",
            "65100.0",
            "64900.0",
            "65050.0",
            "10.0",
            0,
            "0",
            0,
            "0",
            "0",
            "0",
        ]
        for i in range(count)
    ]


def _handler(markets_response: dict, candlesticks_response: dict, klines_response: list[list]):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "external-api.kalshi.com":
            if "candlesticks" in request.url.path:
                return httpx.Response(200, json=candlesticks_response)
            return httpx.Response(200, json=markets_response)
        return httpx.Response(200, json=klines_response)

    return handler


def _build_clients(handler) -> tuple[KalshiClient, BinanceClient]:
    kalshi_transport = httpx.MockTransport(handler)
    binance_transport = httpx.MockTransport(handler)
    kalshi = KalshiClient(
        http_client=ReadOnlyHttpClient(
            base_url="https://external-api.kalshi.com/trade-api/v2", transport=kalshi_transport
        )
    )
    binance = BinanceClient(
        http_client=ReadOnlyHttpClient(
            base_url="https://api.binance.com", transport=binance_transport
        )
    )
    return kalshi, binance


@pytest.mark.asyncio
async def test_build_example_produces_a_labeled_example_with_real_shapes() -> None:
    market = _market("KXBTC-26JUL2300-T75299.99", result="no")
    markets_response = {"markets": [market], "cursor": ""}
    candlesticks_response = _kalshi_candlesticks(50)
    decision_time = CLOSE_TIME - timedelta(seconds=900)
    klines_response = _binance_klines(
        70, int((decision_time - timedelta(minutes=70)).timestamp() * 1000)
    )

    handler = _handler(markets_response, candlesticks_response, klines_response)
    kalshi, binance = _build_clients(handler)
    builder = DatasetBuilder(kalshi, binance)

    example = await builder.build_example(
        market, series_ticker="KXBTC", decision_offset_seconds=900
    )

    assert example is not None
    assert example.ticker == "KXBTC-26JUL2300-T75299.99"
    assert example.label_yes is False
    assert example.decision_time == decision_time
    assert example.market_probability == pytest.approx(0.425)
    assert example.features["kalshi_yes_mid"] == pytest.approx(0.425)
    assert example.features["btc_volatility_1h"] is not None
    # Variables que dependen del libro de órdenes en vivo nunca deben aparecer
    # en un ejemplo histórico (no hay libro de órdenes histórico disponible).
    assert "binance_spread_bps" not in example.features
    assert "kalshi_depth" not in example.features


@pytest.mark.asyncio
async def test_build_example_returns_none_for_incompatible_market() -> None:
    market = _market("ETH-TEST", result="no")
    market["title"] = "Ethereum price range?"
    market["event_ticker"] = "ETH-TEST"
    markets_response = {"markets": [market], "cursor": ""}
    handler = _handler(markets_response, _kalshi_candlesticks(10), _binance_klines(10, 0))
    kalshi, binance = _build_clients(handler)
    builder = DatasetBuilder(kalshi, binance)

    example = await builder.build_example(
        market, series_ticker="KXBTC", decision_offset_seconds=900
    )
    assert example is None


@pytest.mark.asyncio
async def test_build_example_respects_probability_band_and_skips_binance_call() -> None:
    market = _market("KXBTC-26JUL2300-T75299.99", result="no")
    # yes_mid = (0.005+0.010)/2 = 0.0075, fuera de la banda [0.03, 0.97].
    candlesticks_response = _kalshi_candlesticks(50, yes_bid="0.0050", yes_ask="0.0100")

    binance_called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal binance_called
        if request.url.host == "external-api.kalshi.com":
            return httpx.Response(200, json=candlesticks_response)
        binance_called = True
        return httpx.Response(200, json=[])

    kalshi, binance = _build_clients(handler)
    builder = DatasetBuilder(kalshi, binance)

    example = await builder.build_example(
        market,
        series_ticker="KXBTC",
        decision_offset_seconds=900,
        probability_band=(0.03, 0.97),
    )

    assert example is None
    assert binance_called is False


@pytest.mark.asyncio
async def test_retries_on_429_then_succeeds() -> None:
    market = _market("KXBTC-26JUL2300-T75299.99", result="yes")
    markets_response = {"markets": [market], "cursor": ""}
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "external-api.kalshi.com" and "markets" in request.url.path:
            attempts["count"] += 1
            if attempts["count"] == 1:
                return httpx.Response(429, json={"error": "rate limited"})
            return httpx.Response(200, json=markets_response)
        if "candlesticks" in request.url.path:
            return httpx.Response(200, json=_kalshi_candlesticks(50))
        return httpx.Response(200, json=_binance_klines(80, int(OPEN_TIME.timestamp() * 1000)))

    kalshi, binance = _build_clients(handler)
    builder = DatasetBuilder(kalshi, binance)

    markets = await builder._list_settled_markets(  # noqa: SLF001
        "KXBTC", OPEN_TIME - timedelta(days=1), 10
    )
    assert attempts["count"] == 2
    assert len(markets) == 1


@pytest.mark.asyncio
async def test_build_reports_progress_for_every_market() -> None:
    markets_response = {
        "markets": [
            _market("KXBTC-A", result="no"),
            _market("KXBTC-B", result="yes"),
        ],
        "cursor": "",
    }
    decision_time = CLOSE_TIME - timedelta(seconds=900)
    klines_response = _binance_klines(
        70, int((decision_time - timedelta(minutes=70)).timestamp() * 1000)
    )
    handler = _handler(markets_response, _kalshi_candlesticks(50), klines_response)
    kalshi, binance = _build_clients(handler)
    builder = DatasetBuilder(kalshi, binance)

    progress_calls: list[tuple[int, int]] = []
    await builder.build(
        series_ticker="KXBTC",
        lookback_hours=24 * 365,
        limit_markets=10,
        on_progress=lambda completed, total: progress_calls.append((completed, total)),
    )

    assert progress_calls == [(1, 2), (2, 2)]
