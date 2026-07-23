"""Repositorio del registro de modelos (sección 24): candidato -> en
validación -> aprobado -> campeón, o rechazado. Nunca borra una fila — un
modelo retirado conserva su historial completo para auditoría y para poder
revertir de inmediato al campeón anterior (sección 24: "mantén reversión
inmediata al modelo anterior")."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import ModelStatus
from app.models.trained_model import TrainedModel


class ModelRegistryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def register_candidate(
        self,
        *,
        version: str,
        algorithm: str,
        training_run_id: int | None,
        feature_names: list[str],
        metrics: dict[str, Any],
        artifact_path: str,
        artifact_hash: str,
        trained_at: datetime,
    ) -> TrainedModel:
        model = TrainedModel(
            version=version,
            algorithm=algorithm,
            training_run_id=training_run_id,
            status=ModelStatus.CANDIDATE,
            feature_names=feature_names,
            metrics=metrics,
            artifact_path=artifact_path,
            artifact_hash=artifact_hash,
            trained_at=trained_at,
        )
        self._session.add(model)
        await self._session.flush()
        return model

    async def get_champion(self) -> TrainedModel | None:
        result = await self._session.execute(
            select(TrainedModel).where(TrainedModel.status == ModelStatus.CHAMPION)
        )
        return result.scalar_one_or_none()

    async def get_by_version(self, version: str) -> TrainedModel | None:
        result = await self._session.execute(
            select(TrainedModel).where(TrainedModel.version == version)
        )
        return result.scalar_one_or_none()

    async def reject(self, model: TrainedModel, *, reason: str) -> TrainedModel:
        model.status = ModelStatus.REJECTED
        model.approval_reason = reason
        await self._session.flush()
        return model

    async def promote_to_champion(
        self, candidate: TrainedModel, *, reason: str, promoted_at: datetime
    ) -> TrainedModel:
        """Retira al campeón actual (si existe) y promueve `candidate` en su
        lugar. Nunca borra la fila del campeón anterior — queda como
        `RETIRED`, disponible para una reversión inmediata (sección 24)."""

        previous_champion = await self.get_champion()
        if previous_champion is not None:
            previous_champion.status = ModelStatus.RETIRED
            previous_champion.retired_at = promoted_at

        candidate.status = ModelStatus.CHAMPION
        candidate.promoted_at = promoted_at
        candidate.approval_reason = reason
        candidate.promoted_from_version = (
            previous_champion.version if previous_champion is not None else None
        )
        await self._session.flush()
        return candidate

    async def rollback_to(self, version: str, *, rolled_back_at: datetime) -> TrainedModel:
        """Reversión inmediata (sección 24): retira al campeón actual y
        vuelve a promover una versión anterior ya existente en el registro,
        sin reentrenar nada."""

        target = await self.get_by_version(version)
        if target is None:
            raise ValueError(f"No existe ningún modelo registrado con la versión {version!r}.")

        current_champion = await self.get_champion()
        if current_champion is not None and current_champion.version != version:
            current_champion.status = ModelStatus.RETIRED
            current_champion.retired_at = rolled_back_at

        target.status = ModelStatus.CHAMPION
        target.promoted_at = rolled_back_at
        target.retired_at = None
        await self._session.flush()
        return target

    async def list_history(self, limit: int = 50) -> list[TrainedModel]:
        result = await self._session.execute(
            select(TrainedModel).order_by(TrainedModel.trained_at.desc()).limit(limit)
        )
        return list(result.scalars().all())
