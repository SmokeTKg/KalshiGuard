"""Repositorio de `TrainingRun` (sección 14.12): solo inserción y actualización
del propio registro en curso — nunca se reescribe una ejecución ya finalizada
(sección 22: "no reentrenes con observaciones sin resolver" implica que cada
ejecución es un hecho histórico, no una fila mutable de estado)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.training_run import TrainingRun


class TrainingRunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def start(
        self,
        *,
        started_at: datetime,
        dataset_version: str,
        dataset_size: int,
        time_window: dict[str, Any],
        temporal_split: dict[str, Any],
        algorithm: str,
        config: dict[str, Any],
    ) -> TrainingRun:
        run = TrainingRun(
            started_at=started_at,
            dataset_version=dataset_version,
            dataset_size=dataset_size,
            time_window=time_window,
            temporal_split=temporal_split,
            algorithm=algorithm,
            config=config,
            status="RUNNING",
            errors=[],
        )
        self._session.add(run)
        await self._session.flush()
        return run

    async def finish(
        self,
        run: TrainingRun,
        *,
        finished_at: datetime,
        status: str,
        metrics: dict[str, Any] | None = None,
        artifacts: dict[str, Any] | None = None,
        errors: list[str] | None = None,
    ) -> TrainingRun:
        run.finished_at = finished_at
        run.status = status
        run.metrics = metrics
        run.artifacts = artifacts
        run.errors = errors or []
        await self._session.flush()
        return run

    async def list_recent(self, limit: int = 20) -> list[TrainingRun]:
        result = await self._session.execute(
            select(TrainingRun).order_by(TrainingRun.started_at.desc()).limit(limit)
        )
        return list(result.scalars().all())
