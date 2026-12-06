"""Pruebas de MarketDirectionInterpreter con múltiples formulaciones de mercado
(sección 7 de la especificación: "Incluye pruebas unitarias para múltiples
formulaciones.").
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.direction_translation import (
    compute_favorable_directions,
    translate_direction_to_side,
)
from app.domain.entities import NormalizedMarket, RawMarketInput
from app.domain.enums import Comparator, EventType, FavoredSide, MarketCompatibility, PriceDirection
from app.domain.market_direction_interpreter import MarketDirectionInterpreter

interpreter = MarketDirectionInterpreter()

OPEN = datetime(2026, 1, 1, tzinfo=UTC)
CLOSE = OPEN + timedelta(hours=6)


def _raw(**overrides: object) -> RawMarketInput:
    defaults: dict[str, object] = {
        "title": "",
        "subtitle": "",
        "rules_text": "",
        "resolution_source": "Kalshi",
        "open_time": OPEN,
        "close_time": CLOSE,
        "asset": "Bitcoin",
    }
    defaults.update(overrides)
    return RawMarketInput(**defaults)  # type: ignore[arg-type]


class TestFormulacionesReconocidas:
    def test_por_encima_de_umbral(self) -> None:
        market = interpreter.interpret(
            _raw(title="Will Bitcoin be above $100,000 at close on Jan 1?")
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
        assert market.threshold == Decimal("100000")
        assert market.favorable_direction_yes == PriceDirection.UP
        assert market.favorable_direction_no == PriceDirection.DOWN

    def test_por_debajo_de_umbral(self) -> None:
        market = interpreter.interpret(_raw(title="Will Bitcoin be below $80,000?"))
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE
        assert market.threshold == Decimal("80000")
        assert market.favorable_direction_yes == PriceDirection.DOWN
        assert market.favorable_direction_no == PriceDirection.UP

    def test_alcanzar_nivel_es_compatible_pero_sin_traduccion_directa(self) -> None:
        market = interpreter.interpret(
            _raw(title="Will Bitcoin reach $150,000 before the deadline?")
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.TOUCH_LEVEL_BEFORE_DATE
        assert market.threshold == Decimal("150000")
        # Depende de la trayectoria, no de una comparación final simple (sección 8).
        assert market.favorable_direction_yes is None
        assert market.favorable_direction_no is None

    def test_no_alcanzar_nivel(self) -> None:
        market = interpreter.interpret(
            _raw(title="Bitcoin", rules_text="Resolves YES if Bitcoin never reaches $200,000.")
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.FAIL_TO_TOUCH_LEVEL
        assert market.threshold == Decimal("200000")
        assert market.favorable_direction_yes is None

    def test_rango(self) -> None:
        market = interpreter.interpret(
            _raw(title="Bitcoin price between $90,000 and $110,000 at close")
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PRICE_WITHIN_RANGE
        assert market.threshold == Decimal("90000")
        assert market.threshold_high == Decimal("110000")
        assert market.favorable_direction_yes is None

    def test_cambio_porcentual_al_alza(self) -> None:
        market = interpreter.interpret(_raw(title="Will Bitcoin rise by 5% today?"))
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PERCENTAGE_CHANGE
        assert market.comparator == Comparator.GREATER_THAN
        assert market.favorable_direction_yes == PriceDirection.UP

    def test_cambio_porcentual_a_la_baja(self) -> None:
        market = interpreter.interpret(_raw(title="Will Bitcoin fall by 3% today?"))
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PERCENTAGE_CHANGE
        assert market.comparator == Comparator.LESS_THAN
        assert market.favorable_direction_yes == PriceDirection.DOWN

    def test_cierre_diario_con_pista_explicita(self) -> None:
        market = interpreter.interpret(
            _raw(
                title="Bitcoin daily close",
                rules_text="Resolves YES if Bitcoin's daily close is above $95,000.",
            )
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.DAILY_OR_INTRADAY_CLOSE
        assert market.favorable_direction_yes == PriceDirection.UP

    def test_restatement_consistente_no_se_marca_ambiguo(self) -> None:
        market = interpreter.interpret(
            _raw(
                title="Bitcoin above $100,000?",
                rules_text=(
                    "This market resolves YES if Bitcoin is above $100,000. "
                    "It resolves NO if Bitcoin is below $100,000."
                ),
            )
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
        assert market.threshold == Decimal("100000")

    def test_umbral_estructurado_tiene_prioridad_sobre_el_texto(self) -> None:
        market = interpreter.interpret(
            _raw(
                title="Some ambiguous title mentioning both above $1 and below $2",
                structured_comparator=Comparator.GREATER_THAN,
                structured_threshold=Decimal("100000"),
            )
        )
        assert market.compatibility == MarketCompatibility.COMPATIBLE
        assert market.event_type == EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
        assert market.threshold == Decimal("100000")
        assert market.interpretation_confidence == 1.0

    def test_horizonte_se_calcula_desde_apertura_y_cierre(self) -> None:
        market = interpreter.interpret(_raw(title="Will Bitcoin be above $100,000?"))
        assert market.horizon_seconds == int(timedelta(hours=6).total_seconds())


class TestMercadosNoCompatibles:
    def test_activo_distinto_de_bitcoin(self) -> None:
        market = interpreter.interpret(
            _raw(asset="Ethereum", title="Will Ethereum be above $5,000?")
        )
        assert market.compatibility == MarketCompatibility.INCOMPATIBLE
        assert market.incompatibility_reason is not None
        assert "Bitcoin" in market.incompatibility_reason

    def test_metrica_no_direccional(self) -> None:
        market = interpreter.interpret(
            _raw(title="Will Bitcoin's trading volume exceed 50,000 BTC today?")
        )
        assert market.compatibility == MarketCompatibility.INCOMPATIBLE
        assert market.event_type == EventType.UNKNOWN_FORMAT

    def test_senales_contradictorias(self) -> None:
        market = interpreter.interpret(
            _raw(
                title="Bitcoin market",
                rules_text="Resolves YES if Bitcoin is above $90,000 and below $80,000.",
            )
        )
        assert market.compatibility == MarketCompatibility.INCOMPATIBLE

    def test_formato_desconocido(self) -> None:
        market = interpreter.interpret(
            _raw(title="Bitcoin special market ABC-123", rules_text="Refer to appendix Z.")
        )
        assert market.compatibility == MarketCompatibility.INCOMPATIBLE
        assert market.interpretation_confidence == 0.0


class TestTraduccionDireccionLado:
    def _market(self, event_type: EventType, comparator: Comparator | None) -> NormalizedMarket:
        return NormalizedMarket(
            asset="BTC",
            event_type=event_type,
            comparator=comparator,
            threshold=Decimal("100000"),
            threshold_high=None,
            window_start=OPEN,
            window_end=CLOSE,
            resolution_source="Kalshi",
            favorable_direction_yes=None,
            favorable_direction_no=None,
            horizon_seconds=None,
            compatibility=MarketCompatibility.COMPATIBLE,
            incompatibility_reason=None,
            interpretation_confidence=0.9,
        )

    def test_subida_favorece_si_cuando_comparador_es_mayor_que(self) -> None:
        market = self._market(EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE, Comparator.GREATER_THAN)
        result = translate_direction_to_side(PriceDirection.UP, market)
        assert result.favored_side == FavoredSide.YES

    def test_subida_favorece_no_cuando_comparador_es_menor_que(self) -> None:
        market = self._market(EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE, Comparator.LESS_THAN)
        result = translate_direction_to_side(PriceDirection.UP, market)
        assert result.favored_side == FavoredSide.NO

    def test_rango_nunca_traduce_lado(self) -> None:
        market = self._market(EventType.PRICE_WITHIN_RANGE, Comparator.BETWEEN)
        assert translate_direction_to_side(PriceDirection.UP, market).favored_side is None
        assert translate_direction_to_side(PriceDirection.DOWN, market).favored_side is None

    def test_sin_comparador_nunca_traduce_lado(self) -> None:
        market = self._market(EventType.TOUCH_LEVEL_BEFORE_DATE, None)
        assert translate_direction_to_side(PriceDirection.UP, market).favored_side is None

    def test_explicacion_nunca_esta_vacia(self) -> None:
        market = self._market(EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE, Comparator.GREATER_THAN)
        result = translate_direction_to_side(PriceDirection.UP, market)
        assert len(result.explanation) > 0


@pytest.mark.parametrize(
    "comparator,direction,expected_side",
    [
        (Comparator.GREATER_THAN, PriceDirection.UP, FavoredSide.YES),
        (Comparator.GREATER_THAN, PriceDirection.DOWN, FavoredSide.NO),
        (Comparator.LESS_THAN, PriceDirection.UP, FavoredSide.NO),
        (Comparator.LESS_THAN, PriceDirection.DOWN, FavoredSide.YES),
    ],
)
def test_tabla_de_traduccion_completa(
    comparator: Comparator, direction: PriceDirection, expected_side: FavoredSide
) -> None:
    market = NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=comparator,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=OPEN,
        window_end=CLOSE,
        resolution_source="Kalshi",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=0.9,
    )
    assert translate_direction_to_side(direction, market).favored_side == expected_side


class TestComputeFavorableDirections:
    def _market(self, comparator: Comparator | None, event_type: EventType) -> NormalizedMarket:
        return NormalizedMarket(
            asset="BTC",
            event_type=event_type,
            comparator=comparator,
            threshold=Decimal("100000"),
            threshold_high=None,
            window_start=OPEN,
            window_end=CLOSE,
            resolution_source="Kalshi",
            favorable_direction_yes=None,
            favorable_direction_no=None,
            horizon_seconds=None,
            compatibility=MarketCompatibility.COMPATIBLE,
            incompatibility_reason=None,
            interpretation_confidence=0.9,
        )

    def test_greater_than_maps_up_to_yes(self) -> None:
        market = self._market(Comparator.GREATER_THAN, EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE)
        favorable_yes, favorable_no = compute_favorable_directions(market)
        assert favorable_yes == PriceDirection.UP
        assert favorable_no == PriceDirection.DOWN

    def test_less_than_maps_down_to_yes(self) -> None:
        market = self._market(Comparator.LESS_THAN, EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE)
        favorable_yes, favorable_no = compute_favorable_directions(market)
        assert favorable_yes == PriceDirection.DOWN
        assert favorable_no == PriceDirection.UP

    def test_range_market_has_no_favorable_direction(self) -> None:
        market = self._market(Comparator.BETWEEN, EventType.PRICE_WITHIN_RANGE)
        assert compute_favorable_directions(market) == (None, None)

    def test_touch_level_has_no_favorable_direction(self) -> None:
        market = self._market(None, EventType.TOUCH_LEVEL_BEFORE_DATE)
        assert compute_favorable_directions(market) == (None, None)
