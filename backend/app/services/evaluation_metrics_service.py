"""`EvaluationMetricsService` (sección 14.13, fase 7): mide qué tan bien se
comportó el sistema frente a resultados oficiales ya conocidos.

Ninguna métrica se inventa sobre una muestra vacía: cuando no hay suficientes
observaciones, el campo correspondiente es `None`, y el llamador (la API,
sección 38: "muestra métricas con contexto y tamaño de muestra") debe mostrar
el tamaño de muestra junto con cualquier métrica, nunca una métrica sola.

Mientras no haya un modelo `CHAMPION` promovido (fase 8, sección 24), ningún
registro tiene una `probability_estimated` real, así que `brier_score`/
`log_loss`/`calibration_error` seguirán siendo `None` sobre datos reales — el
camino ya existe y está probado, tanto con datos sintéticos como con el
pipeline de entrenamiento real (`docs/VALIDACION_MODELOS.md`), para cuando
eso cambie.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.enums import FavoredSide, ResolutionStatus
from app.domain.probability_metrics import ProbabilityLabelPair
from app.domain.probability_metrics import brier_score as _brier_score
from app.domain.probability_metrics import calibration_error as _calibration_error
from app.domain.probability_metrics import log_loss as _log_loss
from app.models.decision_record import DecisionRecord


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

        pairs: list[ProbabilityLabelPair] = [
            (r.probability_estimated, _official_outcome_is_yes(r) or False)
            for r in resolved
            if r.probability_estimated is not None and _official_outcome_is_yes(r) is not None
        ]

        return EvaluationMetrics(
            sample_size=sample_size,
            hit_count=hit_count,
            miss_count=miss_count,
            abstention_count=abstention_count,
            hit_rate=hit_rate,
            abstention_rate=abstention_rate,
            coverage=coverage,
            probability_sample_size=len(pairs),
            brier_score=_brier_score(pairs),
            log_loss=_log_loss(pairs),
            calibration_error=_calibration_error(pairs),
        )
