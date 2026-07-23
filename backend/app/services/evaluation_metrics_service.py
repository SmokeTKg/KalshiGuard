"""`EvaluationMetricsService` (sección 14.13, fase 7): mide qué tan bien se
comportó el sistema frente a resultados oficiales ya conocidos.

Ninguna métrica se inventa sobre una muestra vacía: cuando no hay suficientes
observaciones, el campo correspondiente es `None`, y el llamador (la API,
sección 38: "muestra métricas con contexto y tamaño de muestra") debe mostrar
el tamaño de muestra junto con cualquier métrica, nunca una métrica sola.

Hoy, con `NoChampionModel` como único modelo (fase 6), ningún registro tiene
todavía una `probability_estimated` real, así que `brier_score`/`log_loss`/
`calibration_error` serán `None` sobre datos reales hasta la fase 8 — el
camino ya existe y está probado con datos sintéticos para cuando eso cambie.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

from app.domain.enums import FavoredSide, ResolutionStatus
from app.models.decision_record import DecisionRecord

MIN_CALIBRATION_SAMPLE = 10
_CALIBRATION_BINS = 5
_LOG_LOSS_EPSILON = 1e-6


@dataclass(frozen=True)
class EvaluationMetrics:
    sample_size: int
    hit_count: int
    miss_count: int
    abstention_count: int
    hit_rate: Decimal | None
    abstention_rate: Decimal | None
    coverage: Decimal | None
    probability_sample_size: int
    brier_score: Decimal | None
    log_loss: Decimal | None
    calibration_error: Decimal | None


def _official_outcome_is_yes(record: DecisionRecord) -> bool | None:
    if record.official_outcome is None:
        return None
    return record.official_outcome == FavoredSide.YES.value


class EvaluationMetricsService:
    def compute(self, records: list[DecisionRecord]) -> EvaluationMetrics:
        resolved = [r for r in records if r.resolved]
        hit_count = sum(1 for r in resolved if r.resolution_status == ResolutionStatus.HIT)
        miss_count = sum(1 for r in resolved if r.resolution_status == ResolutionStatus.MISS)
        abstention_count = sum(
            1 for r in resolved if r.resolution_status == ResolutionStatus.ABSTENTION
        )
        sample_size = len(resolved)

        signal_count = hit_count + miss_count
        hit_rate = Decimal(hit_count) / Decimal(signal_count) if signal_count > 0 else None
        abstention_rate = (
            Decimal(abstention_count) / Decimal(sample_size) if sample_size > 0 else None
        )
        coverage = Decimal(signal_count) / Decimal(sample_size) if sample_size > 0 else None

        with_probability = [
            r
            for r in resolved
            if r.probability_estimated is not None and _official_outcome_is_yes(r) is not None
        ]
        brier_score = self._brier_score(with_probability)
        log_loss = self._log_loss(with_probability)
        calibration_error = self._calibration_error(with_probability)

        return EvaluationMetrics(
            sample_size=sample_size,
            hit_count=hit_count,
            miss_count=miss_count,
            abstention_count=abstention_count,
            hit_rate=hit_rate,
            abstention_rate=abstention_rate,
            coverage=coverage,
            probability_sample_size=len(with_probability),
            brier_score=brier_score,
            log_loss=log_loss,
            calibration_error=calibration_error,
        )

    @staticmethod
    def _brier_score(records: list[DecisionRecord]) -> Decimal | None:
        if not records:
            return None
        total = Decimal(0)
        for record in records:
            probability_yes = record.probability_estimated
            assert probability_yes is not None
            actual = Decimal(1) if _official_outcome_is_yes(record) else Decimal(0)
            total += (probability_yes - actual) ** 2
        return total / Decimal(len(records))

    @staticmethod
    def _log_loss(records: list[DecisionRecord]) -> Decimal | None:
        if not records:
            return None
        total = 0.0
        for record in records:
            probability_yes = float(record.probability_estimated)  # type: ignore[arg-type]
            probability_yes = min(max(probability_yes, _LOG_LOSS_EPSILON), 1 - _LOG_LOSS_EPSILON)
            actual = 1.0 if _official_outcome_is_yes(record) else 0.0
            total += -(
                actual * math.log(probability_yes) + (1 - actual) * math.log(1 - probability_yes)
            )
        return Decimal(str(total / len(records)))

    @staticmethod
    def _calibration_error(records: list[DecisionRecord]) -> Decimal | None:
        """Error de calibración promedio (|probabilidad predicha promedio -
        frecuencia observada| por contenedor), sobre `_CALIBRATION_BINS`
        contenedores de igual ancho. `None` si la muestra es menor que
        `MIN_CALIBRATION_SAMPLE` (sección 38 y sección ~2711: "no optimices
        umbrales usando todo el historial" — tampoco hay que reportar una
        calibración "precisa" sobre una muestra diminuta)."""

        if len(records) < MIN_CALIBRATION_SAMPLE:
            return None

        bins: list[list[DecisionRecord]] = [[] for _ in range(_CALIBRATION_BINS)]
        for record in records:
            probability_yes = float(record.probability_estimated)  # type: ignore[arg-type]
            bin_index = min(int(probability_yes * _CALIBRATION_BINS), _CALIBRATION_BINS - 1)
            bins[bin_index].append(record)

        weighted_error = Decimal(0)
        total = 0
        for bin_records in bins:
            if not bin_records:
                continue
            probabilities: list[Decimal] = []
            for bin_record in bin_records:
                assert bin_record.probability_estimated is not None
                probabilities.append(bin_record.probability_estimated)
            predicted_avg = sum(probabilities, Decimal(0)) / Decimal(len(bin_records))
            observed_rate = Decimal(
                sum(1 for r in bin_records if _official_outcome_is_yes(r))
            ) / Decimal(len(bin_records))
            weighted_error += abs(predicted_avg - observed_rate) * Decimal(len(bin_records))
            total += len(bin_records)

        return weighted_error / Decimal(total) if total > 0 else None
