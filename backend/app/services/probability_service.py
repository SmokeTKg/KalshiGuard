"""`ProbabilityService` (sección 26 del megaprompt).

Hasta que la fase 8 entrene y apruebe un modelo campeón, el único proveedor
real es `NoChampionModel`, que siempre devuelve `None`. Esto no es un defecto:
es la sección 51 ("Experiencia sin modelo aprobado") funcionando como se
espera — el sistema debe declarar `VALIDACIÓN EN CURSO` honestamente en vez de
aparentar una probabilidad que nadie validó.

`ChampionModelPort` es el contrato que la fase 8 implementará de verdad
(leyendo el registro de modelos, sección 24); `ProbabilityService` no necesita
cambiar cuando eso ocurra.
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
    """Único proveedor real hasta la fase 8: no hay modelo campeón todavía."""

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
