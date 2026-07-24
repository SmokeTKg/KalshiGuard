"""Prueba cada rama de `DecisionEngine` en el orden de la sección 29."""

from __future__ import annotations

from decimal import Decimal

from app.config import Settings
from app.domain.entities import NormalizedMarket
from app.domain.enums import (
    Comparator,
    DataQualityLevel,
    EventType,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
    PriceDirection,
    RiskLevel,
)
from app.services.decision_engine import DecisionEngine, DecisionInput
from app.services.market_probability_service import MarketProbabilityAssessment
from app.services.probability_service import ProbabilityAssessment
from app.services.risk_assessment_service import RiskAssessment


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _market(**overrides: object) -> NormalizedMarket:
    defaults: dict[str, object] = dict(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=None,
        window_end=None,
        resolution_source="Kalshi",
        favorable_direction_yes=PriceDirection.UP,
        favorable_direction_no=PriceDirection.DOWN,
        horizon_seconds=7200,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    defaults.update(overrides)
    return NormalizedMarket(**defaults)  # type: ignore[arg-type]


def _no_model() -> ProbabilityAssessment:
    return ProbabilityAssessment(
        available=False,
        probability_yes=None,
        probability_no=None,
        interval_lower=None,
        interval_upper=None,
        uncertainty=None,
        model_version=None,
        calibration_status=None,
        warnings=("NO_CHAMPION_MODEL",),
    )


def _model(prob_yes: str, uncertainty: str = "0.05") -> ProbabilityAssessment:
    p_yes = Decimal(prob_yes)
    margin = Decimal(uncertainty)
    return ProbabilityAssessment(
        available=True,
        probability_yes=p_yes,
        probability_no=1 - p_yes,
        interval_lower=max(Decimal(0), p_yes - margin),
        interval_upper=min(Decimal(1), p_yes + margin),
        uncertainty=margin,
        model_version="v1",
        calibration_status="CALIBRATED",
        warnings=(),
    )


def _market_probability(
    yes_mid: str = "0.55", cost_yes: str = "0.60", cost_no: str = "0.45", reliable: bool = True
) -> MarketProbabilityAssessment:
    return MarketProbabilityAssessment(
        available=True,
        probability_yes=Decimal(yes_mid),
        probability_no=1 - Decimal(yes_mid),
        effective_cost_yes=Decimal(cost_yes),
        effective_cost_no=Decimal(cost_no),
        reliable=reliable,
        warnings=() if reliable else ("LOW_DEPTH",),
    )


def _input(**overrides: object) -> DecisionInput:
    defaults: dict[str, object] = dict(
        market=_market(),
        market_status=MarketStatus.OPEN,
        data_quality=DataQualityLevel.GOOD,
        probability=_no_model(),
        market_probability=_market_probability(),
        risk=RiskAssessment(RiskLevel.LOW, ()),
        time_remaining_seconds=3600,
    )
    defaults.update(overrides)
    return DecisionInput(**defaults)  # type: ignore[arg-type]


engine = DecisionEngine(_settings(min_edge_points=5))


def test_incompatible_market_wins_over_everything_else() -> None:
    decision = engine.decide(_input(market=_market(compatibility=MarketCompatibility.INCOMPATIBLE)))
    assert decision.outcome == OperationalOutcome.INCOMPATIBLE_MARKET
    assert decision.reasons == ("INCOMPATIBLE_MARKET",)


def test_closed_market_is_no_trade() -> None:
    decision = engine.decide(_input(market_status=MarketStatus.CLOSED))
    assert decision.outcome == OperationalOutcome.NO_TRADE
    assert decision.reasons == ("MARKET_CLOSED",)


def test_insufficient_quality_is_missing_data() -> None:
    decision = engine.decide(_input(data_quality=DataQualityLevel.INSUFFICIENT))
    assert decision.outcome == OperationalOutcome.MISSING_DATA


def test_no_probability_anchor_is_missing_data_not_validating() -> None:
    # Arquitectura de dos niveles: la ausencia de una probabilidad disponible
    # (ni campeón ni motor inicial pudieron calcular una para este ciclo) es
    # honestamente "faltan datos indispensables", nunca "todavía no hay
    # historial o modelo entrenado" — esa distinción es responsabilidad de
    # `CascadingModel`/`InitialEngineModel` (`app/services/initial_engine.py`),
    # que siempre intentan producir una predicción real antes de llegar aquí.
    decision = engine.decide(_input())
    assert decision.outcome == OperationalOutcome.MISSING_DATA
    assert decision.reasons == ("NO_PROBABILITY_ANCHOR",)
    assert decision.probability_estimated is None


def test_high_risk_is_no_trade_even_with_a_model() -> None:
    decision = engine.decide(
        _input(
            probability=_model("0.90"), risk=RiskAssessment(RiskLevel.HIGH, ("HIGH_UNCERTAINTY",))
        )
    )
    assert decision.outcome == OperationalOutcome.NO_TRADE
    assert "HIGH_RISK" in decision.reasons
    # La probabilidad estimada ya se muestra, aunque no se opere.
    assert decision.probability_estimated == Decimal("0.90")


def test_uncertainty_above_max_is_no_trade() -> None:
    decision = engine.decide(
        _input(
            probability=_model("0.90", uncertainty="0.30"), risk=RiskAssessment(RiskLevel.LOW, ())
        )
    )
    assert decision.outcome == OperationalOutcome.NO_TRADE
    assert decision.reasons == ("HIGH_UNCERTAINTY",)


def test_unreliable_market_price_is_no_trade() -> None:
    decision = engine.decide(
        _input(probability=_model("0.90"), market_probability=_market_probability(reliable=False))
    )
    assert decision.outcome == OperationalOutcome.NO_TRADE
    assert "UNRELIABLE_MARKET_PRICE" in decision.reasons


def test_insufficient_edge_is_no_trade() -> None:
    # Modelo casi idéntico al mercado -> ventaja insuficiente en ambos lados.
    decision = engine.decide(
        _input(
            probability=_model("0.575", uncertainty="0.01"),
            market_probability=_market_probability(),
        )
    )
    assert decision.outcome == OperationalOutcome.NO_TRADE
    assert decision.reasons == ("INSUFFICIENT_EDGE",)


def test_sufficient_edge_yes_translates_to_up() -> None:
    # p_yes=0.90, coste_yes=0.60, margen=0.05 -> ventaja_si = 0.25 >> umbral 0.05
    decision = engine.decide(_input(probability=_model("0.90", uncertainty="0.05")))
    assert decision.outcome == OperationalOutcome.UP
    assert decision.favored_side.value == "YES"
    assert decision.direction == PriceDirection.UP
    assert decision.edge_points is not None
    assert decision.edge_points > Decimal("5")


def test_sufficient_edge_no_translates_to_down() -> None:
    # p_yes=0.05 -> p_no=0.95, coste_no=0.45, margen=0.05 -> ventaja_no = 0.45
    decision = engine.decide(_input(probability=_model("0.05", uncertainty="0.05")))
    assert decision.outcome == OperationalOutcome.DOWN
    assert decision.favored_side.value == "NO"
    assert decision.direction == PriceDirection.DOWN


def test_untranslatable_direction_is_no_trade() -> None:
    # Ventaja suficiente pero el mercado no tiene una traducción de dirección
    # confiable (p. ej. un mercado de rango, sección 8).
    decision = engine.decide(
        _input(
            market=_market(favorable_direction_yes=None, favorable_direction_no=None),
            probability=_model("0.90", uncertainty="0.05"),
        )
    )
    assert decision.outcome == OperationalOutcome.NO_TRADE
    assert decision.reasons == ("UNTRANSLATABLE_DIRECTION",)


def test_reasons_are_never_empty_for_no_trade() -> None:
    decision = engine.decide(_input(probability=_model("0.575", uncertainty="0.01")))
    assert len(decision.reasons) > 0


def test_market_price_is_always_reported_even_when_incompatible() -> None:
    decision = engine.decide(_input(market=_market(compatibility=MarketCompatibility.INCOMPATIBLE)))
    assert decision.probability_market == Decimal("0.55")
