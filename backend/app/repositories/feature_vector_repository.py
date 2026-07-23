"""Repositorio de `FeatureVector` (sección 14.8)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.feature_vector_builder import FeatureVector as ComputedFeatureVector
from app.models.feature_vector import FeatureVector


class FeatureVectorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(self, computed: ComputedFeatureVector) -> FeatureVector:
        """Persiste un vector de variables. No deduplica por hash: dos cálculos
        con el mismo resultado exacto en el mismo instante son, en la práctica,
        una repetición inofensiva de la misma información, pero cada llamada
        representa un ciclo de decisión real y se conserva (a diferencia de
        `MarketSnapshotRepository`, aquí no hay sondeo redundante que evitar)."""

        row = FeatureVector(
            market_id=computed.market_id,
            timestamp_decision=computed.timestamp_decision,
            feature_version=computed.feature_version,
            values=computed.values,
            content_hash=computed.content_hash,
            label_available=False,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def latest_for_market(self, market_id: int) -> FeatureVector | None:
        result = await self._session.execute(
            select(FeatureVector)
            .where(FeatureVector.market_id == market_id)
            .order_by(FeatureVector.timestamp_decision.desc(), FeatureVector.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
