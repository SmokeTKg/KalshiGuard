"""Prueba el mapeo de una respuesta REAL de producción de Kalshi (capturada el
2026-07-22 en `fixtures/kalshi_markets_open.json`) hacia `RawMarketInput`, y su
interpretación de extremo a extremo con `MarketDirectionInterpreter` (fases 2+3
integradas).
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from app.clients.kalshi_mapper import map_market_to_raw_input
from app.domain.enums import Comparator, EventType, MarketCompatibility, PriceDirection
from app.domain.market_direction_interpreter import MarketDirectionInterpreter

FIXTURES_DIR = Path(__file__).parent / "fixtures"
_FIXTURE_TEXT = (FIXTURES_DIR / "kalshi_markets_open.json").read_text(encoding="utf-8")
MARKETS = json.loads(_FIXTURE_TEXT)["markets"]

interpreter = MarketDirectionInterpreter()


def test_greater_strike_type_maps_to_structured_greater_than() -> None:
    market = next(m for m in MARKETS if m["strike_type"] == "greater")
    raw = map_market_to_raw_input(market)

    assert raw.asset == "Bitcoin"
    assert raw.structured_comparator == Comparator.GREATER_THAN
    assert raw.structured_threshold == Decimal("75249.99")
    assert raw.open_time is not None
    assert raw.close_time is not None
    assert raw.open_time < raw.close_time

    normalized = interpreter.interpret(raw)
    assert normalized.compatibility == MarketCompatibility.COMPATIBLE
    assert normalized.event_type == EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
    assert normalized.interpretation_confidence == 1.0
    assert normalized.favorable_direction_yes == PriceDirection.UP


def test_less_strike_type_maps_to_structured_less_than() -> None:
    market = next(m for m in MARKETS if m["strike_type"] == "less")
    raw = map_market_to_raw_input(market)

    assert raw.structured_comparator == Comparator.LESS_THAN
    assert raw.structured_threshold == Decimal("55750")

    normalized = interpreter.interpret(raw)
    assert normalized.compatibility == MarketCompatibility.COMPATIBLE
    assert normalized.event_type == EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE
    assert normalized.favorable_direction_yes == PriceDirection.DOWN


def test_between_strike_type_maps_to_structured_range() -> None:
    market = next(m for m in MARKETS if m["strike_type"] == "between")
    raw = map_market_to_raw_input(market)

    assert raw.structured_comparator == Comparator.BETWEEN
    assert raw.structured_threshold == Decimal("75000")
    assert raw.structured_threshold_high == Decimal("75249.99")

    normalized = interpreter.interpret(raw)
    assert normalized.compatibility == MarketCompatibility.COMPATIBLE
    assert normalized.event_type == EventType.PRICE_WITHIN_RANGE
    # Un mercado de rango nunca traduce una dirección aislada a un lado (sección 8).
    assert normalized.favorable_direction_yes is None


def test_resolution_source_uses_rules_secondary_when_present() -> None:
    market = MARKETS[0]
    raw = map_market_to_raw_input(market)
    assert raw.resolution_source == market["rules_secondary"]
    assert "CF Benchmarks" in raw.resolution_source


def test_ticker_prefix_identifies_bitcoin_without_relying_on_title_alone() -> None:
    market = dict(MARKETS[0])
    market["title"] = "Ambiguous generic title"
    raw = map_market_to_raw_input(market)
    assert raw.asset == "Bitcoin"
