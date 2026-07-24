"""Pruebas del motor operativo inicial (`app/services/initial_engine.py`):
la puntuación determinista debe responder a la evidencia real, nunca a un
valor fijo, y debe tratar la evidencia alcista y bajista de forma
simétrica (sección 14: "el motor inicial no devuelve siempre 50 %" / "el
motor inicial no tiene sesgo fijo")."""

from __future__ import annotations

from decimal import Decimal

from app.config import Settings
from app.services.initial_engine import (
    BASE_UNCERTAINTY,
    MAX_UNCERTAINTY,
    MOTOR_INICIAL_VERSION,
    CascadingModel,
    InitialEngineModel,
    is_motor_inicial,
)
from app.services.probability_service import ModelPrediction


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _features(**overrides: object) -> dict[str, object]:
    defaults: dict[str, object] = dict(
        base_exceedance_probability=Decimal("0.5"),
        btc_recent_slope_5m=Decimal("0"),
        btc_volatility_5m=Decimal("0.0001"),
        btc_volatility_regime=Decimal("1"),
        binance_spread_bps=Decimal("5"),
        binance_imbalance=Decimal("0"),
        kalshi_spread=Decimal("0.02"),
        kalshi_depth=Decimal("200"),
        kalshi_consistency_gap=Decimal("0.01"),
    )
    defaults.update(overrides)
    return defaults


engine = InitialEngineModel(_settings())


def test_missing_anchor_returns_none_instead_of_inventing_a_probability() -> None:
    prediction = engine.predict(_features(base_exceedance_probability=None))
    assert prediction is None


def test_probability_tracks_the_statistical_anchor_not_a_fixed_value() -> None:
    bullish = engine.predict(_features(base_exceedance_probability=Decimal("0.85")))
    neutral = engine.predict(_features(base_exceedance_probability=Decimal("0.50")))
    bearish = engine.predict(_features(base_exceedance_probability=Decimal("0.15")))

    assert bullish is not None and neutral is not None and bearish is not None
    assert bullish.probability_yes == Decimal("0.85")
    assert neutral.probability_yes == Decimal("0.50")
    assert bearish.probability_yes == Decimal("0.15")
    # Nunca devuelve siempre 50 % — cada entrada distinta produce una salida distinta.
    assert len({bullish.probability_yes, neutral.probability_yes, bearish.probability_yes}) == 3


def test_no_fixed_structural_bias_towards_up_or_down() -> None:
    """Evidencia perfectamente simétrica (misma distancia al 0.5, mismos
    valores absolutos del resto de variables) debe producir probabilidades
    y confianzas simétricas — ninguna rama del motor debe favorecer
    estructuralmente SUBE sobre BAJA o viceversa."""

    bullish = engine.predict(_features(base_exceedance_probability=Decimal("0.70")))
    bearish = engine.predict(_features(base_exceedance_probability=Decimal("0.30")))

    assert bullish is not None and bearish is not None
    assert bullish.probability_yes == 1 - bearish.probability_yes
    assert bullish.uncertainty == bearish.uncertainty


def test_model_version_identifies_the_initial_engine() -> None:
    prediction = engine.predict(_features())
    assert prediction is not None
    assert prediction.model_version == MOTOR_INICIAL_VERSION
    assert is_motor_inicial(prediction.model_version)
    assert not is_motor_inicial("v3-2026-01-15")
    assert not is_motor_inicial(None)


def test_missing_corroborating_features_increase_uncertainty() -> None:
    full_evidence = engine.predict(_features())
    sparse_evidence = engine.predict(
        _features(
            btc_recent_slope_5m=None,
            btc_volatility_5m=None,
            binance_spread_bps=None,
            binance_imbalance=None,
            kalshi_consistency_gap=None,
        )
    )
    assert full_evidence is not None and sparse_evidence is not None
    assert sparse_evidence.uncertainty > full_evidence.uncertainty


def test_wide_kalshi_spread_increases_uncertainty_but_a_normal_spread_does_not() -> None:
    settings = _settings(max_market_spread=0.05)
    model = InitialEngineModel(settings)

    normal = model.predict(_features(kalshi_spread=Decimal("0.03")))
    at_reference = model.predict(_features(kalshi_spread=Decimal("0.05")))
    wide = model.predict(_features(kalshi_spread=Decimal("0.20")))

    assert normal is not None and at_reference is not None and wide is not None
    # Un diferencial igual al de referencia no es "amplio" todavía (mismo
    # criterio que `MarketProbabilityService`: solo penaliza el exceso).
    assert at_reference.uncertainty == normal.uncertainty
    assert wide.uncertainty > normal.uncertainty


def test_low_kalshi_depth_increases_uncertainty_but_ample_depth_does_not() -> None:
    settings = _settings(min_market_depth=50)
    model = InitialEngineModel(settings)

    ample = model.predict(_features(kalshi_depth=Decimal("500")))
    at_reference = model.predict(_features(kalshi_depth=Decimal("50")))
    thin = model.predict(_features(kalshi_depth=Decimal("5")))

    assert ample is not None and at_reference is not None and thin is not None
    assert at_reference.uncertainty == ample.uncertainty
    assert thin.uncertainty > ample.uncertainty


def test_uncertainty_is_always_within_documented_bounds() -> None:
    worst_case = engine.predict(
        _features(
            base_exceedance_probability=Decimal("0.5"),
            btc_recent_slope_5m=None,
            btc_volatility_5m=None,
            binance_spread_bps=None,
            binance_imbalance=None,
            kalshi_consistency_gap=None,
            btc_volatility_regime=Decimal("5"),
            kalshi_spread=Decimal("1"),
            kalshi_depth=Decimal("0"),
        )
    )
    best_case = engine.predict(_features())
    assert worst_case is not None and best_case is not None
    assert BASE_UNCERTAINTY <= best_case.uncertainty <= worst_case.uncertainty <= MAX_UNCERTAINTY


def test_confidence_is_explicitly_not_ml_calibrated() -> None:
    prediction = engine.predict(_features())
    assert prediction is not None
    assert "ML" in prediction.calibration_status or "ml" in prediction.calibration_status.lower()


class _StubModel:
    def __init__(self, prediction: ModelPrediction | None) -> None:
        self._prediction = prediction

    def predict(self, feature_values: dict[str, object]) -> ModelPrediction | None:
        return self._prediction


def test_cascading_model_prefers_a_working_champion() -> None:
    champion_prediction = ModelPrediction(
        probability_yes=Decimal("0.77"),
        uncertainty=Decimal("0.05"),
        model_version="v3-2026-01-15",
        calibration_status="SIGMOID",
    )
    cascading = CascadingModel(champion=_StubModel(champion_prediction), initial_engine=engine)

    result = cascading.predict(_features())

    assert result == champion_prediction


def test_cascading_model_falls_back_when_champion_cannot_predict() -> None:
    cascading = CascadingModel(champion=_StubModel(None), initial_engine=engine)

    result = cascading.predict(_features(base_exceedance_probability=Decimal("0.9")))

    assert result is not None
    assert is_motor_inicial(result.model_version)
    assert result.probability_yes == Decimal("0.9")


def test_cascading_model_uses_initial_engine_when_there_is_no_champion_at_all() -> None:
    cascading = CascadingModel(champion=None, initial_engine=engine)

    result = cascading.predict(_features(base_exceedance_probability=Decimal("0.4")))

    assert result is not None
    assert is_motor_inicial(result.model_version)
