"""`ProbabilityService` (sección 26 de la especificación).

Mientras no haya un modelo `CHAMPION` promovido en el registro (sección 24,
fase 8: `app/ml/champion_model.py::load_champion_model` es quien decide esto
en cada ciclo), el proveedor real es `NoChampionModel`, que siempre devuelve
`None`. Esto no es un defecto: es la sección 51 ("Experiencia sin modelo
aprobado") funcionando como se espera — el sistema debe declarar
`VALIDACIÓN EN CURSO` honestamente en vez de aparentar una probabilidad que
nadie validó.

`ChampionModelPort` es el contrato que `ChampionRegistryModel` (fase 8)
implementa de verdad, leyendo el registro de modelos; `ProbabilityService` no
necesitó cambiar cuando eso ocurrió.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol


@dataclass(frozen=True)
class ModelPrediction:
    probability_yes: Decimal
    uncertainty: Decimal
    model_version: str
    calibration_status: str


class ChampionModelPort(Protocol):
    def predict(self, feature_values: dict[str, Any]) -> ModelPrediction | None: ...


class NoChampionModel:
    """El proveedor cuando no hay ningún modelo `CHAMPION` promovido todavía
    (`load_champion_model` cae aquí por defecto)."""

    def predict(self, feature_values: dict[str, Any]) -> ModelPrediction | None:
        return None


@dataclass(frozen=True)
class ProbabilityAssessment:
    available: bool
    probability_yes: Decimal | None
    probability_no: Decimal | None
    interval_lower: Decimal | None
    interval_upper: Decimal | None
    uncertainty: Decimal | None
    model_version: str | None
    calibration_status: str | None
    warnings: tuple[str, ...]


class ProbabilityService:
    def __init__(self, model: ChampionModelPort) -> None:
        self._model = model

    def assess(self, feature_values: dict[str, Any]) -> ProbabilityAssessment:
        prediction = self._model.predict(feature_values)
        if prediction is None:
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

        p_yes = prediction.probability_yes
        margin = prediction.uncertainty
        return ProbabilityAssessment(
            available=True,
            probability_yes=p_yes,
            probability_no=1 - p_yes,
            interval_lower=max(Decimal(0), p_yes - margin),
            interval_upper=min(Decimal(1), p_yes + margin),
            uncertainty=margin,
            model_version=prediction.model_version,
            calibration_status=prediction.calibration_status,
            warnings=(),
        )
