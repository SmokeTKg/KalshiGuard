from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import ModelStatus
from app.repositories.model_registry_repository import ModelRegistryRepository

T0 = datetime(2026, 1, 1, tzinfo=UTC)


async def _register(repo: ModelRegistryRepository, version: str, trained_at: datetime = T0):
    return await repo.register_candidate(
        version=version,
        algorithm="logistic_regression_calibrated",
        training_run_id=None,
        feature_names=["btc_return_5m"],
        metrics={"brier_score": 0.1},
        artifact_path=f"data/models/{version}.joblib",
        artifact_hash="deadbeef",
        trained_at=trained_at,
    )


async def test_register_candidate_starts_as_candidate(db_session: AsyncSession) -> None:
    repo = ModelRegistryRepository(db_session)
    model = await _register(repo, "v1")
    assert model.status == ModelStatus.CANDIDATE
    assert model.promoted_at is None


async def test_get_champion_is_none_when_nothing_promoted(db_session: AsyncSession) -> None:
    repo = ModelRegistryRepository(db_session)
    await _register(repo, "v1")
    assert await repo.get_champion() is None


async def test_promote_to_champion_with_no_previous_champion(db_session: AsyncSession) -> None:
    repo = ModelRegistryRepository(db_session)
    candidate = await _register(repo, "v1")
    promoted = await repo.promote_to_champion(
        candidate, reason="Mejora el Brier score sobre el baseline.", promoted_at=T0
    )
    assert promoted.status == ModelStatus.CHAMPION
    assert promoted.promoted_from_version is None
    assert await repo.get_champion() == promoted


async def test_promoting_a_new_champion_retires_the_previous_one(db_session: AsyncSession) -> None:
    repo = ModelRegistryRepository(db_session)
    v1 = await _register(repo, "v1")
    await repo.promote_to_champion(v1, reason="primero", promoted_at=T0)

    v2 = await _register(repo, "v2", trained_at=T0 + timedelta(days=1))
    promoted = await repo.promote_to_champion(
        v2, reason="segundo, mejor calibrado", promoted_at=T0 + timedelta(days=1)
    )

    assert promoted.promoted_from_version == "v1"
    champion = await repo.get_champion()
    assert champion is not None
    assert champion.version == "v2"

    retired = await repo.get_by_version("v1")
    assert retired is not None
    assert retired.status == ModelStatus.RETIRED
    assert retired.retired_at is not None


async def test_reject_sets_status_and_reason(db_session: AsyncSession) -> None:
    repo = ModelRegistryRepository(db_session)
    candidate = await _register(repo, "v1")
    rejected = await repo.reject(candidate, reason="No supera al baseline de mercado.")
    assert rejected.status == ModelStatus.REJECTED
    assert rejected.approval_reason == "No supera al baseline de mercado."


async def test_rollback_to_a_previous_version_restores_it_as_champion(
    db_session: AsyncSession,
) -> None:
    repo = ModelRegistryRepository(db_session)
    v1 = await _register(repo, "v1")
    await repo.promote_to_champion(v1, reason="primero", promoted_at=T0)
    v2 = await _register(repo, "v2", trained_at=T0 + timedelta(days=1))
    await repo.promote_to_champion(v2, reason="segundo", promoted_at=T0 + timedelta(days=1))

    rolled_back = await repo.rollback_to("v1", rolled_back_at=T0 + timedelta(days=2))
    assert rolled_back.status == ModelStatus.CHAMPION
    assert rolled_back.retired_at is None

    now_retired = await repo.get_by_version("v2")
    assert now_retired is not None
    assert now_retired.status == ModelStatus.RETIRED


async def test_rollback_to_unknown_version_raises(db_session: AsyncSession) -> None:
    repo = ModelRegistryRepository(db_session)
    with pytest.raises(ValueError, match="no-existe"):
        await repo.rollback_to("no-existe", rolled_back_at=T0)
