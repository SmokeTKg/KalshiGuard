"""Cliente de solo lectura para la API pública spot de Binance (sección 9.2).

Verificado contra la documentación oficial vigente
(developers.binance.com/docs/binance-spot-api-docs) el 2026-07-22, y contra
producción real (BTCUSDT) el mismo día. Todos los métodos son `GET` sobre
`ReadOnlyHttpClient`.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.config import get_settings
from app.security.readonly_http_client import ReadOnlyHttpClient

DEFAULT_SYMBOL = "BTCUSDT"


class BinanceClient:
    def __init__(
        self, http_client: ReadOnlyHttpClient | None = None, base_url: str | None = None
    ) -> None:
        self._client = http_client or ReadOnlyHttpClient(
            base_url=base_url or get_settings().binance_base_url
        )

    async def get_book_ticker(self, symbol: str = DEFAULT_SYMBOL) -> dict[str, Decimal]:
        """`GET /api/v3/ticker/bookTicker` — mejor bid/ask y su tamaño."""

        response = await self._client.get("/api/v3/ticker/bookTicker", params={"symbol": symbol})
        data = response.json()
        return {
            "bid_price": Decimal(data["bidPrice"]),
            "bid_qty": Decimal(data["bidQty"]),
            "ask_price": Decimal(data["askPrice"]),
            "ask_qty": Decimal(data["askQty"]),
        }

    async def get_order_book_snapshot(
        self, symbol: str = DEFAULT_SYMBOL, limit: int = 1000
    ) -> dict[str, Any]:
        """`GET /api/v3/depth` — instantánea inicial para reconstruir el libro local."""

        params = {"symbol": symbol, "limit": limit}
        response = await self._client.get("/api/v3/depth", params=params)
        data: dict[str, Any] = response.json()
        return data

    async def get_klines(
        self,
        symbol: str = DEFAULT_SYMBOL,
        interval: str = "1m",
        start_time_ms: int | None = None,
        end_time_ms: int | None = None,
        limit: int = 500,
    ) -> list[list[Any]]:
        """`GET /api/v3/klines` — velas."""

        params: dict[str, Any] = {"symbol": symbol, "interval": interval, "limit": limit}
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        response = await self._client.get("/api/v3/klines", params=params)
        result: list[list[Any]] = response.json()
        return result

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> BinanceClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()
