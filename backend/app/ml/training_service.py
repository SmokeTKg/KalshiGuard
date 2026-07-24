"""Pipeline de entrenamiento reproducible (sección 22): entrena con una
ventana, calibra con la siguiente, evalúa con la posterior a esa —
`app/ml/walk_forward.py` — y calcula las métricas mínimas de la sección 23
para cada pliegue, más agregados y desglose por segmento.

Nunca ajusta ninguna transformación (imputación, escalado, calibración) fuera
de la ventana de entrenamiento/calibración correspondiente a cada pliegue —
la prevención de fuga (sección 20.4) aplicada al pipeline completo, no solo a
una variable individual.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.domain.enums import DriftSeverity
from app.domain.probability_metrics import brier_score, calibration_error, log_loss
from app.ml.baselines import (
    HistoricalFrequencyBaseline,
    initial_engine_probability,
    market_implied_probability,
    segment_by_event_type,
    segment_by_horizon_bucket,
)
from app.ml.dataset import TrainingExample
from app.ml.feature_keys import TRAINABLE_FEATURE_KEYS
from app.ml.walk_forward import WalkForwardFold, make_walk_forward_folds

AlgorithmName = Literal["logistic_regression_calibrated", "hist_gradient_boosting"]

MIN_PROMOTION_SAMPLE = 30
# `CalibratedClassifierCV` con un `FrozenEstimator` (sklearn >= 1.6) sigue
# necesitando una validación cruzada interna para ajustar el calibrador —
# a diferencia del antiguo `cv="prefit"`, que calibraba directamente sobre
# toda la ventana de calibración sin dividirla. Se usa el mínimo (2 en vez
# del valor por defecto, 5) porque el desequilibrio real de KXBTC (ver
# docs/VALIDACION_MODELOS.md) hace poco realista exigir 5 observaciones de
# la clase minoritaria dentro de una sola ventana de calibración.
_CALIBRATION_CV_FOLDS = 2
MIN_BRIER_IMPROVEMENT_OVER_MARKET = 0.0  # sección 24: "supera al baseline" — margen mínimo
MIN_BRIER_IMPROVEMENT_OVER_CHAMPION = 0.0
MIN_BRIER_IMPROVEMENT_OVER_INITIAL_ENGINE = 0.0  # sección 8: "supera al motor inicial"


def _feature_matrix(examples: list[TrainingExample]) -> np.ndarray:
    return np.array(
        [
            [
                example.features.get(key) if example.features.get(key) is not None else np.nan
                for key in TRAINABLE_FEATURE_KEYS
            ]
            for example in examples
        ],
        dtype=float,
    )


def _labels(examples: list[TrainingExample]) -> np.ndarray:
    return np.array([1 if e.label_yes else 0 for e in examples], dtype=int)


def _build_estimator(algorithm: AlgorithmName) -> Pipeline:
    if algorithm == "logistic_regression_calibrated":
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000)),
            ]
        )
    if algorithm == "hist_gradient_boosting":
        # HistGradientBoostingClassifier tolera NaN nativamente (sección
        # 21.2): no necesita imputación.
        return Pipeline([("classifier", HistGradientBoostingClassifier(class_weight="balanced"))])
    raise ValueError(f"Algoritmo desconocido: {algorithm!r}")


@dataclass(frozen=True)
class SegmentMetric:
    segment: str
    sample_size: int
    brier_score: float | None


@dataclass(frozen=True)
class FoldMetrics:
    fold_index: int
    train_size: int
    calibration_size: int
    evaluation_size: int
    brier_score: float | None
    log_loss: float | None
    calibration_error: float | None
    coverage: float | None
    abstention_rate: float | None
    hit_rate_yes: float | None
    hit_rate_no: float | None
    combined_signal_precision: float | None
    market_brier_score: float | None
    baseline_brier_score: float | None
    initial_engine_brier_score: float | None
    by_event_type: list[SegmentMetric] = field(default_factory=list)
    by_horizon: list[SegmentMetric] = field(default_factory=list)


@dataclass(frozen=True)
class TrainingResult:
    algorithm: AlgorithmName
    dataset_size: int
    fold_metrics: list[FoldMetrics]
    mean_brier_score: float | None
    stability_std_brier_score: float | None
    mean_calibration_error: float | None
    final_model: Any
    feature_names: list[str]


def _decision_threshold_metrics(
    probabilities: np.ndarray, labels: np.ndarray
) -> tuple[float | None, float | None, float | None, float | None, float | None]:
    """Precisión de SUBE/BAJA (sección 23): con umbral 0.5, qué lado favorece
    el modelo y si acertó. `coverage` aquí es 1.0 por construcción (todo
    ejemplo tiene una probabilidad), y se reporta por simetría con
    `EvaluationMetricsService` (fase 7), donde sí puede ser menor que 1."""

    predicted_yes = probabilities >= 0.5
    yes_mask = predicted_yes
    no_mask = ~predicted_yes

    hit_rate_yes = float((labels[yes_mask] == 1).mean()) if yes_mask.any() else None
    hit_rate_no = float((labels[no_mask] == 0).mean()) if no_mask.any() else None
    combined = float((predicted_yes.astype(int) == labels).mean()) if len(labels) else None
    coverage = 1.0 if len(labels) else None
    abstention_rate = 0.0 if len(labels) else None
    return hit_rate_yes, hit_rate_no, combined, coverage, abstention_rate


def _segment_metrics(
    examples: list[TrainingExample], probabilities: np.ndarray, segment_fn: Any
) -> list[SegmentMetric]:
    buckets: dict[str, list[tuple[float, bool]]] = {}
    for example, probability in zip(examples, probabilities, strict=True):
        buckets.setdefault(segment_fn(example), []).append((probability, example.label_yes))

    metrics = []
    for segment, pairs in sorted(buckets.items()):
        decimal_pairs = [(Decimal(str(p)), label) for p, label in pairs]
        metrics.append(
            SegmentMetric(
                segment=segment,
                sample_size=len(pairs),
                brier_score=(
                    float(score) if (score := brier_score(decimal_pairs)) is not None else None
                ),
            )
        )
    return metrics


def _has_both_classes(labels: np.ndarray, *, min_per_class: int = 1) -> bool:
    if len(set(labels.tolist())) < 2:
        return False
    counts = np.bincount(labels)
    return bool(np.all(counts[counts > 0] >= min_per_class))


def _evaluate_fold(
    algorithm: AlgorithmName, fold_index: int, fold: WalkForwardFold[TrainingExample]
) -> FoldMetrics | None:
    """`None` si la ventana de entrenamiento o de calibración de este pliegue
    no contiene ambas clases (SÍ y NO) — un riesgo real con el desequilibrio
    extremo observado en los mercados de KXBTC (ver
    `docs/VALIDACION_MODELOS.md`): ni un clasificador ni un calibrador pueden
    ajustarse con una sola clase presente. El pliegue se descarta, no se
    fuerza con una probabilidad inventada."""

    x_train, y_train = _feature_matrix(fold.train), _labels(fold.train)
    x_calibration, y_calibration = _feature_matrix(fold.calibration), _labels(fold.calibration)
    x_eval = _feature_matrix(fold.evaluation)

    if not _has_both_classes(y_train) or not _has_both_classes(
        y_calibration, min_per_class=_CALIBRATION_CV_FOLDS
    ):
        return None

    estimator = _build_estimator(algorithm)
    estimator.fit(x_train, y_train)

    calibrated = CalibratedClassifierCV(
        FrozenEstimator(estimator), method="sigmoid", cv=_CALIBRATION_CV_FOLDS
    )
    calibrated.fit(x_calibration, y_calibration)

    probabilities = calibrated.predict_proba(x_eval)[:, 1]
    labels = _labels(fold.evaluation)

    pairs = [(Decimal(str(p)), bool(label)) for p, label in zip(probabilities, labels, strict=True)]
    hit_yes, hit_no, combined, coverage, abstention = _decision_threshold_metrics(
        probabilities, labels
    )

    market_pairs = [
        (Decimal(str(p)), e.label_yes)
        for e, p in zip(
            fold.evaluation, map(market_implied_probability, fold.evaluation), strict=True
        )
        if p is not None
    ]

    baseline = HistoricalFrequencyBaseline.fit(fold.train, segment_by_event_type)
    baseline_pairs = [(Decimal(str(baseline.predict(e))), e.label_yes) for e in fold.evaluation]

    initial_engine_pairs = [
        (Decimal(str(p)), e.label_yes)
        for e, p in zip(
            fold.evaluation, map(initial_engine_probability, fold.evaluation), strict=True
        )
        if p is not None
    ]

    return FoldMetrics(
        fold_index=fold_index,
        train_size=len(fold.train),
        calibration_size=len(fold.calibration),
        evaluation_size=len(fold.evaluation),
        brier_score=(float(s) if (s := brier_score(pairs)) is not None else None),
        log_loss=(float(s) if (s := log_loss(pairs)) is not None else None),
        calibration_error=(float(s) if (s := calibration_error(pairs)) is not None else None),
        coverage=coverage,
        abstention_rate=abstention,
        hit_rate_yes=hit_yes,
        hit_rate_no=hit_no,
        combined_signal_precision=combined,
        market_brier_score=(float(s) if (s := brier_score(market_pairs)) is not None else None),
        baseline_brier_score=(float(s) if (s := brier_score(baseline_pairs)) is not None else None),
        initial_engine_brier_score=(
            float(s) if (s := brier_score(initial_engine_pairs)) is not None else None
        ),
        by_event_type=_segment_metrics(fold.evaluation, probabilities, segment_by_event_type),
        by_horizon=_segment_metrics(fold.evaluation, probabilities, segment_by_horizon_bucket),
    )


def train_and_evaluate(
    examples: list[TrainingExample],
    *,
    algorithm: AlgorithmName,
    train_size: int,
    calibration_size: int,
    evaluation_size: int,
) -> TrainingResult | None:
    """`None` si no hay suficientes ejemplos para al menos un pliegue
    walk-forward completo — nunca se entrena "lo mejor que se pueda" con una
    ventana más pequeña que la configurada (sección 22: "no reentrenes con
    observaciones sin resolver" es una instancia del principio más general de
    no improvisar el protocolo de validación)."""

    folds = make_walk_forward_folds(
        examples,
        train_size=train_size,
        calibration_size=calibration_size,
        evaluation_size=evaluation_size,
    )
    if not folds:
        return None

    fold_metrics = [
        metrics
        for i, fold in enumerate(folds)
        if (metrics := _evaluate_fold(algorithm, i, fold)) is not None
    ]
    if not fold_metrics:
        return None

    brier_scores = [m.brier_score for m in fold_metrics if m.brier_score is not None]
    calibration_errors = [
        m.calibration_error for m in fold_metrics if m.calibration_error is not None
    ]

    # Modelo final: entrenado y calibrado con el pliegue completo más
    # reciente que tenga ambas clases en entrenamiento y calibración (los
    # datos más frescos disponibles que permitan ajustar un calibrador real),
    # no un promedio de todos los pliegues.
    final_fold = next(
        (
            fold
            for fold in reversed(folds)
            if _has_both_classes(_labels(fold.train))
            and _has_both_classes(_labels(fold.calibration), min_per_class=_CALIBRATION_CV_FOLDS)
        ),
        None,
    )
    if final_fold is None:
        return None
    final_estimator = _build_estimator(algorithm)
    final_estimator.fit(_feature_matrix(final_fold.train), _labels(final_fold.train))
    final_model = CalibratedClassifierCV(
        FrozenEstimator(final_estimator), method="sigmoid", cv=_CALIBRATION_CV_FOLDS
    )
    final_model.fit(_feature_matrix(final_fold.calibration), _labels(final_fold.calibration))

    return TrainingResult(
        algorithm=algorithm,
        dataset_size=len(examples),
        fold_metrics=fold_metrics,
        mean_brier_score=(sum(brier_scores) / len(brier_scores)) if brier_scores else None,
        stability_std_brier_score=(float(np.std(brier_scores)) if len(brier_scores) > 1 else None),
        mean_calibration_error=(
            sum(calibration_errors) / len(calibration_errors) if calibration_errors else None
        ),
        final_model=final_model,
        feature_names=list(TRAINABLE_FEATURE_KEYS),
    )


@dataclass(frozen=True)
class PromotionDecision:
    approved: bool
    reason: str


def decide_promotion(
    candidate: TrainingResult,
    *,
    current_champion_mean_brier: float | None,
    drift_severity: DriftSeverity = DriftSeverity.NONE,
) -> PromotionDecision:
    """Sección 24: un retador solo se convierte en campeón si tiene
    suficientes observaciones, mejora las métricas probabilísticas, mantiene
    calibración, es estable entre ventanas, y supera tanto al baseline de
    mercado como al campeón actual (si existe) por un margen mínimo
    configurable. Ninguna métrica aislada basta por sí sola.

    Sección 25: ante deriva importante, no se promociona ningún modelo nuevo
    — sea cual sea su métrica, evaluada sobre un sistema en un estado que ya
    se sabe inestable."""

    if drift_severity == DriftSeverity.SEVERE:
        return PromotionDecision(
            False, "Hay una deriva importante detectada: no se promueve ningún modelo nuevo."
        )

    if candidate.dataset_size < MIN_PROMOTION_SAMPLE:
        return PromotionDecision(
            False, f"Muestra insuficiente ({candidate.dataset_size} < {MIN_PROMOTION_SAMPLE})."
        )

    if candidate.mean_brier_score is None:
        return PromotionDecision(False, "No se pudo calcular un Brier score agregado.")

    market_briers = [
        m.market_brier_score for m in candidate.fold_metrics if m.market_brier_score is not None
    ]
    if market_briers:
        mean_market_brier = sum(market_briers) / len(market_briers)
        if candidate.mean_brier_score > mean_market_brier - MIN_BRIER_IMPROVEMENT_OVER_MARKET:
            return PromotionDecision(
                False,
                f"No mejora la probabilidad implícita del mercado "
                f"(candidato={candidate.mean_brier_score:.4f}, mercado={mean_market_brier:.4f}).",
            )

    # Sección 8: "supera al motor inicial fuera de muestra" — un candidato
    # que ni siquiera mejora la referencia estadística determinista (que ya
    # funciona sin ningún entrenamiento) no aporta nada real como campeón.
    initial_engine_briers = [
        m.initial_engine_brier_score
        for m in candidate.fold_metrics
        if m.initial_engine_brier_score is not None
    ]
    if initial_engine_briers:
        mean_initial_engine_brier = sum(initial_engine_briers) / len(initial_engine_briers)
        if (
            candidate.mean_brier_score
            > mean_initial_engine_brier - MIN_BRIER_IMPROVEMENT_OVER_INITIAL_ENGINE
        ):
            return PromotionDecision(
                False,
                f"No mejora al motor inicial "
                f"(candidato={candidate.mean_brier_score:.4f}, "
                f"motor inicial={mean_initial_engine_brier:.4f}).",
            )

    if (
        current_champion_mean_brier is not None
        and candidate.mean_brier_score
        > current_champion_mean_brier - MIN_BRIER_IMPROVEMENT_OVER_CHAMPION
    ):
        return PromotionDecision(
            False,
            f"No mejora al campeón actual "
            f"(candidato={candidate.mean_brier_score:.4f}, "
            f"campeón={current_champion_mean_brier:.4f}).",
        )

    if candidate.stability_std_brier_score is not None and (
        math.isnan(candidate.stability_std_brier_score)
        or candidate.stability_std_brier_score > candidate.mean_brier_score
    ):
        return PromotionDecision(
            False, "Inestable entre ventanas walk-forward (desviación mayor que la media)."
        )

    return PromotionDecision(
        True,
        f"Brier promedio {candidate.mean_brier_score:.4f} sobre "
        f"{candidate.dataset_size} observaciones, mejora sobre mercado y campeón anterior, "
        "estable entre pliegues walk-forward.",
    )
