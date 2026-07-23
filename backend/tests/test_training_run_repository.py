from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.training_run_repository import TrainingRunRepository

T0 = datetime(2026, 1, 1, tzinfo=UTC)


async def test_start_creates_a_running_training_run(db_session: AsyncSession) -> None:
    repo = TrainingRunRepository(db_session)
    run = await repo.start(
        started_at=T0,
        dataset_version="v1",
        dataset_size=500,
        time_window={"since": "2026-01-01"},
        temporal_split={"train": 300, "calibration": 100, "evaluation": 100},
        algorithm="logistic_regression_calibrated",
        config={"C": 1.0},
    )
    assert run.id is not None
    assert run.status == "RUNNING"
    assert run.finished_at is None


async def test_finish_records_metrics_and_status(db_session: AsyncSession) -> None:
    repo = TrainingRunRepository(db_session)
    run = await repo.start(
        started_at=T0,
        dataset_version="v1",
        dataset_size=500,
        time_window={},
        temporal_split={},
        algorithm="logistic_regression_calibrated",
        config={},
    )
    updated = await repo.finish(
        run,
        finished_at=T0,
        status="COMPLETED",
        metrics={"brier_score": 0.1},
        artifacts={"path": "data/models/v1.joblib"},
    )
    assert updated.status == "COMPLETED"
    assert updated.metrics == {"brier_score": 0.1}
    assert updated.errors == []


async def test_list_recent_orders_by_started_at_descending(db_session: AsyncSession) -> None:
    repo = TrainingRunRepository(db_session)
    await repo.start(
        started_at=T0,
        dataset_version="v1",
        dataset_size=1,
        time_window={},
        temporal_split={},
        algorithm="a",
        config={},
    )
    await repo.start(
        started_at=T0 + timedelta(days=1),
        dataset_version="v1",
        dataset_size=1,
        time_window={},
        temporal_split={},
        algorithm="a",
        config={},
    )
    recent = await repo.list_recent()
    assert recent[0].started_at == T0 + timedelta(days=1)
