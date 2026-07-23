"""Descubrimiento de mercados de Bitcoin en Kalshi (secciones 5.1, 10, 43).

Une el cliente de Kalshi (fase 3), el mapeo a `RawMarketInput`, el intérprete
de dominio (fase 2) y el repositorio de mercados (fase 4) en un único ciclo
idempotente: puede llamarse tantas veces como se quiera (p. ej. cada
`MARKET_REFRESH_SECONDS`) sin crear duplicados, porque `MarketRepository.upsert`
usa `external_ticker` como clave natural.
"""

from __future__ import annotations

from typing import Any

from app.clients.kalshi_client import KalshiClient
from app.clients.kalshi_mapper import map_market_to_raw_input
from app.domain.enums import MarketStatus
from app.domain.market_direction_interpreter import MarketDirectionInterpreter
from app.models.market import Market
from app.repositories.market_repository import MarketRepository

DEFAULT_BITCOIN_SERIES_TICKERS = ("KXBTC",)

_KALSHI_STATUS_TO_MARKET_STATUS: dict[str, MarketStatus] = {
    "unopened": MarketStatus.CLOSED,
    "open": MarketStatus.OPEN,
    "active": MarketStatus.OPEN,
    "paused": MarketStatus.CLOSED,
    "closed": MarketStatus.CLOSED,
    "settled": MarketStatus.RESOLVED,
    "finalized": MarketStatus.RESOLVED,
}


def map_kalshi_status(raw_status: str | None) -> MarketStatus:
    return _KALSHI_STATUS_TO_MARKET_STATUS.get((raw_status or "").lower(), MarketStatus.CLOSED)


class MarketDiscoveryService:
    def __init__(
        self,
        kalshi_client: KalshiClient,
        market_repository: MarketRepository,
        interpreter: MarketDirectionInterpreter | None = None,
        series_tickers: tuple[str, ...] = DEFAULT_BITCOIN_SERIES_TICKERS,
    ) -> None:
        self._kalshi_client = kalshi_client
        self._market_repository = market_repository
        self._interpreter = interpreter or MarketDirectionInterpreter()
        self._series_tickers = series_tickers

    async def discover_and_store(
        self, *, status: str | None = None, limit: int = 200
    ) -> list[Market]:
        stored: list[Market] = []
        for series_ticker in self._series_tickers:
            response = await self._kalshi_client.list_markets(
                series_ticker=series_ticker, status=status, limit=limit
            )
            for raw_market in response.get("markets", []):
                stored.append(await self._store_one(series_ticker, raw_market))
        return stored

    async def _store_one(self, series_ticker: str, raw_market: dict[str, Any]) -> Market:
        raw_input = map_market_to_raw_input(raw_market)
        normalized = self._interpreter.interpret(raw_input)
        return await self._market_repository.upsert(
            external_ticker=str(raw_market["ticker"]),
            series_ticker=series_ticker,
            title=raw_input.title,
            subtitle=raw_input.subtitle,
            rules_text=raw_input.rules_text,
            status=map_kalshi_status(raw_market.get("status")),
            normalized=normalized,
        )
