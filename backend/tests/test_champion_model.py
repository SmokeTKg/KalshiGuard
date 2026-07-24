"""Pruebas de `champion_model.py` (fase 8, endurecidas en la fase 10, sección
41: "verificación de hash antes de cargar un modelo")."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import joblib
import numpy as np
import pytest
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.ml.champion_model import ChampionRegistryModel, load_champion_model
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.initial_engine import CascadingModel, is_motor_inicial

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _fit_dummy_estimator() -> Pipeline:
    return _fit_dummy_estimator_with_features(1)


async def _register_champion(
    session: AsyncSession, artifact_path: Path, *, artifact_hash: str | None = None
) -> None:
    registry = ModelRegistryRepository(session)
    candidate = await registry.register_candidate(
        version="v1",
        algorithm="logistic_regression_calibrated",
        training_run_id=None,
        feature_names=["btc_return_5m"],
        metrics={"mean_calibration_error": 0.08},
        artifact_path=str(artifact_path),
        artifact_hash=artifact_hash or hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
        trained_at=T0,
    )
    await registry.promote_to_champion(candidate, reason="prueba", promoted_at=T0)
    await session.commit()


@pytest.mark.asyncio
async def test_returns_no_champion_model_when_registry_is_empty(db_session: AsyncSession) -> None:
    model = await load_champion_model(db_session, model_directory=".", settings=_settings())
    assert isinstance(model, CascadingModel)
    assert model.champion is None
    # Sección 9: sin ningún campeón registrado, el sistema sigue produciendo
    # una predicción real vía el motor inicial en vez de quedarse sin nada.
    prediction = model.predict({"base_exceedance_probability": "0.7"})
    assert prediction is not None
    assert is_motor_inicial(prediction.model_version)


@pytest.mark.asyncio
async def test_returns_no_champion_model_when_artifact_file_is_missing(
    db_session: AsyncSession, tmp_path: Path
) -> None:
    missing_path = tmp_path / "does-not-exist.joblib"
    registry = ModelRegistryRepository(db_session)
    candidate = await registry.register_candidate(
        version="v1",
        algorithm="logistic_regression_calibrated",
        training_run_id=None,
        feature_names=["btc_return_5m"],
        metrics={},
        artifact_path=str(missing_path),
        artifact_hash="deadbeef",
        trained_at=T0,
    )
    await registry.promote_to_champion(candidate, reason="prueba", promoted_at=T0)
    await db_session.commit()

    model = await load_champion_model(
        db_session, model_directory=str(tmp_path), settings=_settings()
    )
    assert isinstance(model, CascadingModel)
    assert model.champion is None


@pytest.mark.asyncio
async def test_returns_no_champion_model_when_artifact_hash_does_not_match(
    db_session: AsyncSession, tmp_path: Path
) -> None:
    artifact_path = tmp_path / "v1.joblib"
    joblib.dump(_fit_dummy_estimator(), artifact_path)
    await _register_champion(db_session, artifact_path, artifact_hash="0" * 64)

    model = await load_champion_model(
        db_session, model_directory=str(tmp_path), settings=_settings()
    )
    assert isinstance(model, CascadingModel)
    assert model.champion is None


@pytest.mark.asyncio
async def test_detects_tampering_after_registration(
    db_session: AsyncSession, tmp_path: Path
) -> None:
    """Si el archivo cambia después de registrarse (corrupción o manipulación),
    la verificación de hash lo rechaza en vez de cargarlo de todas formas."""

    artifact_path = tmp_path / "v1.joblib"
    joblib.dump(_fit_dummy_estimator(), artifact_path)
    await _register_champion(db_session, artifact_path)

    artifact_path.write_bytes(b"contenido completamente distinto")

    model = await load_champion_model(
        db_session, model_directory=str(tmp_path), settings=_settings()
    )
    assert isinstance(model, CascadingModel)
    assert model.champion is None


@pytest.mark.asyncio
async def test_loads_and_predicts_when_hash_matches(
    db_session: AsyncSession, tmp_path: Path
) -> None:
    artifact_path = tmp_path / "v1.joblib"
    joblib.dump(_fit_dummy_estimator(), artifact_path)
    await _register_champion(db_session, artifact_path)

    model = await load_champion_model(
        db_session, model_directory=str(tmp_path), settings=_settings()
    )
    assert isinstance(model, CascadingModel)
    assert isinstance(model.champion, ChampionRegistryModel)

    prediction = model.predict({"btc_return_5m": 1.0})
    assert prediction is not None
    assert 0 <= prediction.probability_yes <= 1
    assert prediction.model_version == "v1"


def _fit_dummy_estimator_with_features(count: int) -> Pipeline:
    """Replica `training_service._build_estimator` para `logistic_regression_calibrated`
    (imputer + clasificador): un `LogisticRegression` desnudo no tolera `NaN`,
    pero el pipeline real que se entrena y sirve en producción sí, vía
    `SimpleImputer`."""

    x = np.array([[0.0] * count, [1.0] * count, [0.0] * count, [1.0] * count])
    y = np.array([0, 1, 0, 1])
    estimator = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("classifier", LogisticRegression()),
        ]
    )
    estimator.fit(x, y)
    return estimator


def test_predict_widens_uncertainty_when_features_are_missing() -> None:
    model = ChampionRegistryModel(
        version="v1",
        feature_names=["a", "b", "c", "d"],
        estimator=_fit_dummy_estimator_with_features(4),
        base_uncertainty=Decimal("0.1"),
    )
    full = model.predict({"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0})
    partial = model.predict({"a": 1.0})
    assert full is not None
    assert partial is not None
    assert partial.uncertainty > full.uncertainty


def test_predict_returns_none_on_inference_failure() -> None:
    class _BrokenEstimator:
        def predict_proba(self, _row: object) -> object:
            raise RuntimeError("boom")

    model = ChampionRegistryModel(
        version="v1",
        feature_names=["a"],
        estimator=_BrokenEstimator(),
        base_uncertainty=Decimal("0.1"),
    )
    assert model.predict({"a": 1.0}) is None
