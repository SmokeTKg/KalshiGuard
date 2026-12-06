"""Cliente de solo lectura para la API pública de Kalshi (sección 9.1).

Deliberadamente NO incluye un método de libro de órdenes: `GET
/markets/{ticker}/orderbook` exige autenticación (`KALSHI-ACCESS-KEY` /
`-SIGNATURE` / `-TIMESTAMP`), verificado contra la documentación oficial
vigente en `docs.kalshi.com` el 2026-07-22. La sección 9.1 de la especificación es
explícita: "No uses endpoints privados." KalshiGuard usa en su lugar el mejor
precio de compra/venta y su tamaño (`yes_bid_dollars`, `yes_ask_dollars`,
`yes_bid_size_fp`, `yes_ask_size_fp`, etc.), que sí forman parte de la
respuesta pública de `GET /markets`. Ver `docs/FUENTES_DE_DATOS.md`.

Todos los métodos de este cliente son `GET` sobre `ReadOnlyHttpClient`, que no
expone verbos de escritura.
"""

from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.security.readonly_http_client import ReadOnlyHttpClient


class KalshiClient:
    """Envoltorio fino sobre los endpoints públicos de `trade-api/v2` de Kalshi."""

    def __init__(
        self, http_client: ReadOnlyHttpClient | None = None, base_url: str | None = None
    ) -> None:
        self._client = http_client or ReadOnlyHttpClient(
            base_url=base_url or get_settings().kalshi_base_url
        )

    async def list_markets(
        self,
        *,
        series_ticker: str | None = None,
        tickers: str | None = None,
        status: str | None = None,
        limit: int = 100,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """`GET /markets` — público, sin autenticación."""

        params: dict[str, Any] = {"limit": limit}
        if series_ticker:
            params["series_ticker"] = series_ticker
        if tickers:
            params["tickers"] = tickers
        if status:
            params["status"] = status
        if cursor:
            params["cursor"] = cursor
        response = await self._client.get("/markets", params=params)
        result: dict[str, Any] = response.json()
        return result

    async def get_market(self, ticker: str) -> dict[str, Any]:
        """`GET /markets/{ticker}` — público, sin autenticación."""

        response = await self._client.get(f"/markets/{ticker}")
        data: dict[str, Any] = response.json()
        market: dict[str, Any] = data["market"]
        return market

    async def list_events(
        self,
        *,
        series_ticker: str | None = None,
        status: str | None = None,
        limit: int = 200,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """`GET /events` — público, sin autenticación."""

        params: dict[str, Any] = {"limit": limit}
        if series_ticker:
            params["series_ticker"] = series_ticker
        if status:
            params["status"] = status
        if cursor:
            params["cursor"] = cursor
        response = await self._client.get("/events", params=params)
        result: dict[str, Any] = response.json()
        return result

    async def get_candlesticks(
        self,
        *,
        series_ticker: str,
        ticker: str,
        start_ts: int,
        end_ts: int,
        period_interval: int,
    ) -> dict[str, Any]:
        """`GET /series/{series_ticker}/markets/{ticker}/candlesticks` — público.

        `period_interval` en minutos: 1, 60 o 1440 (sección 9.1: "Historial o velas").
        """

        response = await self._client.get(
            f"/series/{series_ticker}/markets/{ticker}/candlesticks",
            params={
                "start_ts": start_ts,
                "end_ts": end_ts,
                "period_interval": period_interval,
            },
        )
        result: dict[str, Any] = response.json()
        return result

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> KalshiClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()
