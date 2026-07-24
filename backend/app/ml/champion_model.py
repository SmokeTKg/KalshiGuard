"""`ChampionModelPort` real (fase 8): lee el modelo campeón vigente del
registro (sección 24) y lo usa para predecir en producción.

`load_champion_model` es la única función async de este módulo — hace la
consulta a la base de datos y carga el artefacto de `joblib` (E/S de disco,
razonablemente rápida para un archivo pequeño) una sola vez por invocación.
El objeto `ChampionRegistryModel` resultante implementa `predict` de forma
síncrona, tal como exige `ChampionModelPort` (`app/services/probability_service.py`) —
por eso la carga ocurre antes de construir `DecisionOrchestrator`, no dentro
de él.

Si no hay ningún modelo `CHAMPION` en el registro todavía, o si el artefacto
registrado no carga (falta, hash no coincide) o falla al predecir, el
resultado siempre se envuelve en `CascadingModel` (sección 9: "rollback al
motor inicial"), que cae automáticamente al motor inicial determinista
(`InitialEngineModel`) en la misma llamada — nunca se devuelve una ausencia
total de predicción disponible solo porque el campeón no está en condiciones
de operar.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.initial_engine import CascadingModel, InitialEngineModel
from app.services.probability_service import ChampionModelPort, ModelPrediction

logger = structlog.get_logger(__name__)

_MIN_UNCERTAINTY = Decimal("0.05")
_MAX_UNCERTAINTY = Decimal("0.5")
_MISSING_FEATURE_PENALTY_WEIGHT = Decimal("0.3")


def _to_float(value: Any) -> float:
    if value is None:
        return float("nan")
    return float(value)


@dataclass(frozen=True)
class ChampionRegistryModel:
    """Envoltorio síncrono sobre un artefacto ya cargado (sección 24). No
    vuelve a tocar la base de datos ni el disco en `predict` — todo lo que
    necesita ya se cargó en `load_champion_model`."""

    version: str
    feature_names: list[str]
    estimator: Any
    base_uncertainty: Decimal

    def predict(self, feature_values: dict[str, Any]) -> ModelPrediction | None:
        row = [[_to_float(feature_values.get(name)) for name in self.feature_names]]
        try:
            probability_yes = float(self.estimator.predict_proba(row)[0][1])
        except Exception:  # noqa: BLE001 — un fallo de inferencia no debe tumbar la decisión
            return None

        missing = sum(1 for name in self.feature_names if feature_values.get(name) is None)
        missing_fraction = Decimal(missing) / Decimal(max(1, len(self.feature_names)))
        uncertainty = min(
            _MAX_UNCERTAINTY,
            max(
                _MIN_UNCERTAINTY,
                self.base_uncertainty + missing_fraction * _MISSING_FEATURE_PENALTY_WEIGHT,
            ),
        )

        return ModelPrediction(
            probability_yes=Decimal(str(round(probability_yes, 6))),
            uncertainty=uncertainty,
            model_version=self.version,
            calibration_status="SIGMOID",
        )


async def load_champion_model(
    session: AsyncSession, *, model_directory: str, settings: Settings
) -> ChampionModelPort:
    initial_engine = InitialEngineModel(settings)

    champion = await ModelRegistryRepository(session).get_champion()
    if champion is None:
        return CascadingModel(champion=None, initial_engine=initial_engine)

    artifact_path = Path(champion.artifact_path)
    if not artifact_path.is_absolute():
        artifact_path = Path(model_directory) / artifact_path.name
    if not artifact_path.exists():
        logger.error(
            "artefacto_de_modelo_no_encontrado", version=champion.version, path=str(artifact_path)
        )
        return CascadingModel(champion=None, initial_engine=initial_engine)

    # Sección 41: "Verificación de hash antes de cargar un modelo" — nunca se
    # deserializa un artefacto (joblib usa pickle internamente, que puede
    # ejecutar código arbitrario) sin antes confirmar que su contenido sigue
    # siendo exactamente el que se registró al entrenar. Un archivo corrupto o
    # modificado se rechaza, nunca se carga "por si acaso".
    actual_hash = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    if actual_hash != champion.artifact_hash:
        logger.error(
            "hash_de_artefacto_no_coincide",
            version=champion.version,
            path=str(artifact_path),
        )
        return CascadingModel(champion=None, initial_engine=initial_engine)

    estimator = joblib.load(artifact_path)
    metrics = champion.metrics or {}
    base_uncertainty = Decimal(
        str(
            metrics.get("mean_calibration_error") or metrics.get("stability_std_brier_score") or 0.1
        )
    )

    champion_model = ChampionRegistryModel(
        version=champion.version,
        feature_names=list(champion.feature_names),
        estimator=estimator,
        base_uncertainty=base_uncertainty,
    )
    # Incluso con un campeón cargado con éxito, `CascadingModel` sigue
    # cayendo al motor inicial si el campeón alguna vez falla al predecir en
    # un ciclo concreto (variables incompatibles, excepción de inferencia) —
    # sección 9: el rollback es automático, no depende de que el problema se
    # detecte antes de servir la predicción.
    return CascadingModel(champion=champion_model, initial_engine=initial_engine)
