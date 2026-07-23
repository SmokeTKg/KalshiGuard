from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from app.domain.enums import DriftSeverity, EventType
from app.ml.dataset import TrainingExample
from app.ml.feature_keys import TRAINABLE_FEATURE_KEYS
from app.ml.training_service import PromotionDecision, decide_promotion, train_and_evaluate

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _synthetic_examples(n: int, *, seed: int = 42) -> list[TrainingExample]:
    """Genera ejemplos sintéticos donde `threshold_normalized_distance` predice
    limpiamente la etiqueta (con algo de ruido) — sirve para confirmar que el
    pipeline recupera una señal real quando existe, no solo que no lanza
    excepciones."""

    rng = random.Random(seed)
    examples = []
    for i in range(n):
        signal = rng.uniform(-3, 3)
        noisy_signal = signal + rng.gauss(0, 0.5)
        label_yes = noisy_signal > 0
        features: dict[str, float | None] = {
            key: rng.gauss(0, 1) for key in TRAINABLE_FEATURE_KEYS
        }
        features["threshold_normalized_distance"] = signal
        features["kalshi_yes_mid"] = 0.5
        examples.append(
            TrainingExample(
                ticker=f"KXBTC-TEST-{i}",
                decision_time=T0 + timedelta(minutes=i),
                close_time=T0 + timedelta(minutes=i, seconds=900),
                horizon_seconds=3600,
                event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
                label_yes=label_yes,
                market_probability=0.5,
                features=features,
            )
        )
    return examples


def test_returns_none_when_not_enough_examples_for_a_single_fold() -> None:
    examples = _synthetic_examples(10)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=50,
        calibration_size=20,
        evaluation_size=20,
    )
    assert result is None


def test_recovers_real_signal_better_than_the_market_baseline() -> None:
    examples = _synthetic_examples(300)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=150,
        calibration_size=50,
        evaluation_size=50,
    )
    assert result is not None
    assert result.mean_brier_score is not None
    market_briers = [
        m.market_brier_score for m in result.fold_metrics if m.market_brier_score is not None
    ]
    assert market_briers
    mean_market_brier = sum(market_briers) / len(market_briers)
    # El mercado siempre dice 0.5 (sin información); el modelo con la señal
    # real debe batirlo claramente.
    assert result.mean_brier_score < mean_market_brier


def test_fold_metrics_report_train_calibration_evaluation_sizes() -> None:
    examples = _synthetic_examples(240)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=120,
        calibration_size=40,
        evaluation_size=40,
    )
    assert result is not None
    for fold in result.fold_metrics:
        assert fold.train_size == 120
        assert fold.calibration_size == 40
        assert fold.evaluation_size == 40


def test_hist_gradient_boosting_also_trains_successfully() -> None:
    examples = _synthetic_examples(240)
    result = train_and_evaluate(
        examples,
        algorithm="hist_gradient_boosting",
        train_size=120,
        calibration_size=40,
        evaluation_size=40,
    )
    assert result is not None
    assert result.algorithm == "hist_gradient_boosting"


def test_decide_promotion_rejects_when_sample_too_small() -> None:
    examples = _synthetic_examples(28)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=14,
        calibration_size=8,
        evaluation_size=6,
    )
    assert result is not None
    decision = decide_promotion(result, current_champion_mean_brier=None)
    assert isinstance(decision, PromotionDecision)
    assert decision.approved is False
    assert "insuficiente" in decision.reason.lower()


def test_decide_promotion_approves_a_genuinely_better_candidate() -> None:
    examples = _synthetic_examples(300)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=150,
        calibration_size=50,
        evaluation_size=50,
    )
    assert result is not None
    decision = decide_promotion(result, current_champion_mean_brier=None)
    assert decision.approved is True


def test_decide_promotion_rejects_when_champion_already_better() -> None:
    examples = _synthetic_examples(300)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=150,
        calibration_size=50,
        evaluation_size=50,
    )
    assert result is not None
    assert result.mean_brier_score is not None
    decision = decide_promotion(
        result, current_champion_mean_brier=result.mean_brier_score / 10
    )
    assert decision.approved is False
    assert "no mejora al campeón" in decision.reason.lower()


def test_decide_promotion_rejects_during_severe_drift_regardless_of_metrics() -> None:
    examples = _synthetic_examples(300)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=150,
        calibration_size=50,
        evaluation_size=50,
    )
    assert result is not None
    decision = decide_promotion(
        result, current_champion_mean_brier=None, drift_severity=DriftSeverity.SEVERE
    )
    assert decision.approved is False
    assert "deriva" in decision.reason.lower()


def test_decide_promotion_allows_promotion_with_no_or_minor_drift() -> None:
    examples = _synthetic_examples(300)
    result = train_and_evaluate(
        examples,
        algorithm="logistic_regression_calibrated",
        train_size=150,
        calibration_size=50,
        evaluation_size=50,
    )
    assert result is not None
    decision = decide_promotion(
        result, current_champion_mean_brier=None, drift_severity=DriftSeverity.MINOR
    )
    assert decision.approved is True
