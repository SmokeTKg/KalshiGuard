"""Métricas de calibración probabilística puras (secciones 21.3, 23): Brier
score, pérdida logarítmica y error de calibración por contenedores.

Operan sobre pares `(probabilidad_de_sí, ocurrió_sí)` — sin acceso a base de
datos ni a ningún modelo concreto — para que tanto `EvaluationMetricsService`
(fase 7, sobre `DecisionRecord` ya resueltos) como el pipeline de
entrenamiento (fase 8, sobre observaciones históricas) compartan exactamente
la misma aritmética en vez de reimplementarla dos veces.
"""

from __future__ import annotations

import math
from decimal import Decimal

MIN_CALIBRATION_SAMPLE = 10
DEFAULT_CALIBRATION_BINS = 5
_LOG_LOSS_EPSILON = 1e-6

ProbabilityLabelPair = tuple[Decimal, bool]


def brier_score(pairs: list[ProbabilityLabelPair]) -> Decimal | None:
    if not pairs:
        return None
    total = Decimal(0)
    for probability_yes, actual_yes in pairs:
        actual = Decimal(1) if actual_yes else Decimal(0)
        total += (probability_yes - actual) ** 2
    return total / Decimal(len(pairs))


def log_loss(pairs: list[ProbabilityLabelPair]) -> Decimal | None:
    if not pairs:
        return None
    total = 0.0
    for probability_yes, actual_yes in pairs:
        probability = min(max(float(probability_yes), _LOG_LOSS_EPSILON), 1 - _LOG_LOSS_EPSILON)
        actual = 1.0 if actual_yes else 0.0
        total += -(actual * math.log(probability) + (1 - actual) * math.log(1 - probability))
    return Decimal(str(total / len(pairs)))


def calibration_error(
    pairs: list[ProbabilityLabelPair],
    *,
    bins: int = DEFAULT_CALIBRATION_BINS,
    min_sample: int = MIN_CALIBRATION_SAMPLE,
) -> Decimal | None:
    """Error de calibración promedio (|probabilidad predicha promedio -
    frecuencia observada| por contenedor), ponderado por tamaño de
    contenedor. `None` si la muestra total es menor que `min_sample` — no hay
    que fingir precisión sobre una muestra diminuta (sección ~2711: "no
    optimices umbrales usando todo el historial")."""

    if len(pairs) < min_sample:
        return None

    buckets: list[list[ProbabilityLabelPair]] = [[] for _ in range(bins)]
    for probability_yes, actual_yes in pairs:
        index = min(int(float(probability_yes) * bins), bins - 1)
        buckets[index].append((probability_yes, actual_yes))

    weighted_error = Decimal(0)
    total = 0
    for bucket in buckets:
        if not bucket:
            continue
        predicted_avg = sum((p for p, _ in bucket), Decimal(0)) / Decimal(len(bucket))
        observed_rate = Decimal(sum(1 for _, actual in bucket if actual)) / Decimal(len(bucket))
        weighted_error += abs(predicted_avg - observed_rate) * Decimal(len(bucket))
        total += len(bucket)

    return weighted_error / Decimal(total) if total > 0 else None
