"""`DriftDetectionService` (sección 25 del megaprompt).

Observa un subconjunto deliberado y honesto de las once señales que lista la
sección 25 — las que se pueden calcular hoy con datos ya persistidos, sin
inventar una serie histórica que no existe:

- **Calibración reciente**: Brier score de las decisiones resueltas
  recientes (`EvaluationMetricsService`, fase 7) comparado contra el Brier
  score del campeón vigente en el momento de su entrenamiento (fase 8).
- **Tasa de abstención**: proporción de decisiones `ABSTENTION` en una
  ventana reciente comparada contra una ventana base más larga.
- **Calidad de datos**: proporción de decisiones con calidad `INSUFICIENTE`
  reciente comparada contra la ventana base.
- **Frecuencia de mercados**: cuántos mercados abiertos y compatibles existen
  ahora mismo, comparado contra un mínimo esperado configurable.

Cada comparación exige una muestra mínima (`settings.drift_min_sample_size`)
en ambas ventanas antes de arriesgar una severidad — con menos, se reporta
`NONE` honestamente ("sin datos suficientes"), nunca una deriva inventada
sobre un puñado de observaciones (mismo principio que
`EvaluationMetricsService` y `app/domain/probability_metrics.py`).

**Simplificación documentada**: distribución de variables, volatilidad,
liquidez, diferenciales, dispersión entre modelos y latencia (también
listadas en la sección 25) no se implementan todavía como señales de deriva
formales — requerirían mantener una serie histórica propia de esas métricas
que hoy no se persiste. Ver `docs/DERIVA_Y_OPERACION.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain.enums import DataQualityLevel, DriftSeverity, ResolutionStatus
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.evaluation_metrics_service import EvaluationMetricsService

_SEVERITY_RANK = {DriftSeverity.NONE: 0, DriftSeverity.MINOR: 1, DriftSeverity.SEVERE: 2}


@dataclass(frozen=True)
class DriftSignalResult:
    name: str
    severity: DriftSeverity
    message: str
    context: dict[str, Any]


@dataclass(frozen=True)
class DriftAssessment:
    overall_severity: DriftSeverity
    signals: tuple[DriftSignalResult, ...]


def _worst(signals: tuple[DriftSignalResult, ...]) -> DriftSeverity:
    if not signals:
        return DriftSeverity.NONE
    return max((s.severity for s in signals), key=lambda sev: _SEVERITY_RANK[sev])


class DriftDetectionService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._decision_repo = DecisionRecordRepository(session)
        self._market_repo = MarketRepository(session)
        self._model_registry = ModelRegistryRepository(session)

    async def assess(self, as_of: datetime) -> DriftAssessment:
        signals = (
            await self._assess_calibration_drift(as_of),
            await self._assess_rate_drift(
                as_of,
                name="ABSTENTION_RATE",
                predicate=lambda record: record.resolution_status == ResolutionStatus.ABSTENTION,
                label="tasa de abstención",
            ),
            await self._assess_rate_drift(
                as_of,
                name="DATA_QUALITY",
                predicate=lambda record: record.data_quality == DataQualityLevel.INSUFFICIENT,
                label="proporción de calidad de datos insuficiente",
            ),
            await self._assess_market_frequency_drift(),
        )
        return DriftAssessment(overall_severity=_worst(signals), signals=signals)

    async def _assess_calibration_drift(self, as_of: datetime) -> DriftSignalResult:
        champion = await self._model_registry.get_champion()
        if champion is None:
            return DriftSignalResult(
                "CALIBRATION",
                DriftSeverity.NONE,
                "Sin modelo campeón todavía: no hay calibración que comparar.",
                {},
            )

        training_brier = (champion.metrics or {}).get("mean_brier_score")
        if training_brier is None:
            return DriftSignalResult(
                "CALIBRATION",
                DriftSeverity.NONE,
                "El campeón vigente no registró un Brier score de entrenamiento.",
                {},
            )

        since = as_of - timedelta(days=self._settings.drift_recent_window_days)
        rows = await self._decision_repo.list_history(since=since, until=as_of, limit=5000)
        recent_records = [record for record, _ in rows]
        recent_metrics = EvaluationMetricsService().compute(recent_records)

        if recent_metrics.probability_sample_size < self._settings.drift_min_sample_size:
            return DriftSignalResult(
                "CALIBRATION",
                DriftSeverity.NONE,
                "Sin datos suficientes todavía para evaluar la calibración reciente.",
                {"sample_size": recent_metrics.probability_sample_size},
            )

        recent_brier = float(recent_metrics.brier_score or 0)
        ratio = recent_brier / float(training_brier) if float(training_brier) > 0 else 1.0
        context = {
            "recent_brier_score": recent_brier,
            "training_brier_score": float(training_brier),
            "ratio": ratio,
            "sample_size": recent_metrics.probability_sample_size,
        }
        if ratio >= self._settings.drift_calibration_ratio_severe:
            return DriftSignalResult(
                "CALIBRATION",
                DriftSeverity.SEVERE,
                "La calibración se deterioró de forma importante desde el entrenamiento.",
                context,
            )
        if ratio >= self._settings.drift_calibration_ratio_minor:
            return DriftSignalResult(
                "CALIBRATION",
                DriftSeverity.MINOR,
                "La calibración del modelo se deterioró levemente frente al entrenamiento.",
                context,
            )
        return DriftSignalResult(
            "CALIBRATION",
            DriftSeverity.NONE,
            "La calibración del modelo sigue siendo consistente.",
            context,
        )

    async def _assess_rate_drift(
        self,
        as_of: datetime,
        *,
        name: str,
        predicate: Any,
        label: str,
    ) -> DriftSignalResult:
        recent_since = as_of - timedelta(days=self._settings.drift_recent_window_days)
        baseline_since = as_of - timedelta(days=self._settings.drift_baseline_window_days)

        recent_rows = await self._decision_repo.list_history(
            since=recent_since, until=as_of, limit=5000
        )
        baseline_rows = await self._decision_repo.list_history(
            since=baseline_since, until=recent_since, limit=5000
        )
        recent = [record for record, _ in recent_rows]
        baseline = [record for record, _ in baseline_rows]

        if (
            len(recent) < self._settings.drift_min_sample_size
            or len(baseline) < self._settings.drift_min_sample_size
        ):
            return DriftSignalResult(
                name,
                DriftSeverity.NONE,
                f"Sin datos suficientes todavía para comparar la {label}.",
                {"recent_sample": len(recent), "baseline_sample": len(baseline)},
            )

        recent_rate = sum(1 for r in recent if predicate(r)) / len(recent)
        baseline_rate = sum(1 for r in baseline if predicate(r)) / len(baseline)
        delta = recent_rate - baseline_rate
        context = {
            "recent_rate": recent_rate,
            "baseline_rate": baseline_rate,
            "delta": delta,
            "recent_sample": len(recent),
            "baseline_sample": len(baseline),
        }
        if delta >= self._settings.drift_rate_delta_severe:
            return DriftSignalResult(
                name,
                DriftSeverity.SEVERE,
                f"La {label} subió de forma importante frente a lo habitual.",
                context,
            )
        if delta >= self._settings.drift_rate_delta_minor:
            return DriftSignalResult(
                name,
                DriftSeverity.MINOR,
                f"La {label} subió levemente frente a lo habitual.",
                context,
            )
        return DriftSignalResult(
            name, DriftSeverity.NONE, f"La {label} se mantiene dentro de lo habitual.", context
        )

    async def _assess_market_frequency_drift(self) -> DriftSignalResult:
        open_markets = await self._market_repo.list_open_compatible()
        count = len(open_markets)
        minimum = self._settings.drift_min_expected_open_markets
        context = {"open_compatible_markets": count, "minimum_expected": minimum}
        if count == 0:
            return DriftSignalResult(
                "MARKET_FREQUENCY",
                DriftSeverity.SEVERE,
                "No hay ningún mercado abierto y compatible en este momento.",
                context,
            )
        if count < minimum:
            return DriftSignalResult(
                "MARKET_FREQUENCY",
                DriftSeverity.MINOR,
                "Hay menos mercados abiertos y compatibles de lo habitual.",
                context,
            )
        return DriftSignalResult(
            "MARKET_FREQUENCY",
            DriftSeverity.NONE,
            "La cantidad de mercados abiertos y compatibles es la habitual.",
            context,
        )
