"""Convierte un objeto de mercado real de la API de Kalshi en `RawMarketInput`.

Basado en la forma real de la respuesta de `GET /markets`, verificada contra
producción el 2026-07-22 (ver `backend/tests/fixtures/kalshi_markets_open.json`,
una captura real). Kalshi no incluye un campo `asset` explícito: el activo se
infiere del prefijo del ticker/event_ticker (p. ej. `KXBTC-...`). Tampoco
incluye un campo `resolution_source` dedicado; se usa `rules_secondary`
(cuando existe) porque en la práctica describe la fuente de precios oficial
(p. ej. el índice CF Benchmarks BRTI), o si no `rules_primary`.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from app.domain.entities import RawMarketInput
from app.domain.enums import Comparator

_BITCOIN_TICKER_PREFIXES = ("KXBTC", "BTC")

_STRIKE_TYPE_TO_COMPARATOR: dict[str, Comparator] = {
    "greater": Comparator.GREATER_THAN,
    "greater_or_equal": Comparator.GREATER_THAN,
    "less": Comparator.LESS_THAN,
    "less_or_equal": Comparator.LESS_THAN,
    "between": Comparator.BETWEEN,
}


def _parse_kalshi_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _looks_like_bitcoin(market: dict[str, Any]) -> bool:
    ticker = str(market.get("ticker", ""))
    event_ticker = str(market.get("event_ticker", ""))
    return any(
        ticker.upper().startswith(prefix) or event_ticker.upper().startswith(prefix)
        for prefix in _BITCOIN_TICKER_PREFIXES
    )


def map_market_to_raw_input(market: dict[str, Any]) -> RawMarketInput:
    """Traduce un objeto `market` de `GET /markets` a `RawMarketInput`.

    No decide compatibilidad ni dirección aquí — eso es responsabilidad
    exclusiva de `MarketDirectionInterpreter` (fase 2). Esta función solo
    normaliza el transporte: nombres de campo de Kalshi -> campos de dominio.
    """

    asset = "Bitcoin" if _looks_like_bitcoin(market) else str(market.get("ticker", ""))

    strike_type = market.get("strike_type")
    comparator = _STRIKE_TYPE_TO_COMPARATOR.get(strike_type) if strike_type else None

    threshold: Decimal | None = None
    threshold_high: Decimal | None = None
    if comparator == Comparator.GREATER_THAN and market.get("floor_strike") is not None:
        threshold = Decimal(str(market["floor_strike"]))
    elif comparator == Comparator.LESS_THAN and market.get("cap_strike") is not None:
        threshold = Decimal(str(market["cap_strike"]))
    elif comparator == Comparator.BETWEEN:
        if market.get("floor_strike") is not None:
            threshold = Decimal(str(market["floor_strike"]))
        if market.get("cap_strike") is not None:
            threshold_high = Decimal(str(market["cap_strike"]))
        if threshold is None or threshold_high is None:
            comparator = None  # datos de rango incompletos: no confiar en ellos

    resolution_source = market.get("rules_secondary") or market.get("rules_primary") or "Kalshi"

    return RawMarketInput(
        title=str(market.get("title", "")),
        subtitle=str(market.get("subtitle") or market.get("yes_sub_title") or ""),
        rules_text=" ".join(
            part
            for part in (market.get("rules_primary"), market.get("rules_secondary"))
            if part
        ),
        resolution_source=str(resolution_source),
        open_time=_parse_kalshi_timestamp(market.get("open_time")),
        close_time=_parse_kalshi_timestamp(market.get("close_time")),
        resolution_time=_parse_kalshi_timestamp(market.get("expected_expiration_time")),
        asset=asset,
        symbol=str(market.get("ticker", "")),
        timezone="UTC",
        structured_comparator=comparator,
        structured_threshold=threshold,
        structured_threshold_high=threshold_high,
    )
