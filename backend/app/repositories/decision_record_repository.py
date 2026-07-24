"""Repositorio de `DecisionRecord` (sección 14.9 y 30): solo `create` y
`latest_for_market`/`history_for_market` para lectura. `attach_resolution` es
la única operación de "actualización" permitida, y solo toca los campos de
resolución — nunca la predicción original (sección 67: "no modifiques
decisiones antiguas")."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import (
    DataQualityLevel,
    FavoredSide,
    OperationalOutcome,
    PriceDirection,
    ResolutionStatus,
    RiskLevel,
)
from app.domain.outcome_classification import classify_resolution
from app.models.decision_record import DecisionRecord
from app.models.market import Market


class DecisionRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        market_id: int,
        timestamp_decision: datetime,
        outcome: OperationalOutcome,
        risk: RiskLevel,
        data_quality: DataQualityLevel,
        reasons: list[str],
        direction: PriceDirection | None = None,
        favored_side: FavoredSide | None = None,
        probability_estimated: Decimal | None = None,
        probability_market: Decimal | None = None,
        edge_points: Decimal | None = None,
        interval_lower: Decimal | None = None,
        interval_upper: Decimal | None = None,
        uncertainty: Decimal | None = None,
        model_version: str | None = None,
        feature_version: str | None = None,
        effective_config: dict[str, Any] | None = None,
        input_hash: str | None = None,
        time_remaining_seconds: int | None = None,
        decision_origin: str | None = None,
        operable: bool | None = None,
    ) -> DecisionRecord:
        record = DecisionRecord(
            market_id=market_id,
            timestamp_decision=timestamp_decision,
            outcome=outcome,
            direction=direction,
            favored_side=favored_side,
            probability_estimated=probability_estimated,
            probability_market=probability_market,
            edge_points=edge_points,
            interval_lower=interval_lower,
            interval_upper=interval_upper,
            uncertainty=uncertainty,
            risk=risk,
            data_quality=data_quality,
            reasons=reasons,
            model_version=model_version,
            feature_version=feature_version,
            effective_config=effective_config,
            input_hash=input_hash,
            time_remaining_seconds=time_remaining_seconds,
            decision_origin=decision_origin,
            operable=operable,
            resolved=False,
            resolution_status=ResolutionStatus.PENDING,
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def latest_for_market(self, market_id: int) -> DecisionRecord | None:
        result = await self._session.execute(
            select(DecisionRecord)
            .where(DecisionRecord.market_id == market_id)
            .order_by(DecisionRecord.timestamp_decision.desc(), DecisionRecord.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def history_for_market(self, market_id: int, limit: int = 100) -> list[DecisionRecord]:
        result = await self._session.execute(
            select(DecisionRecord)
            .where(DecisionRecord.market_id == market_id)
            .order_by(DecisionRecord.timestamp_decision.desc(), DecisionRecord.id.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_unresolved_for_market(
        self, market_id: int, limit: int = 500
    ) -> list[DecisionRecord]:
        """Registros de un mercado aún sin resolver (fase 7: candidatos a
        adjuntarles un resultado oficial una vez que el mercado cierra)."""

        result = await self._session.execute(
            select(DecisionRecord)
            .where(DecisionRecord.market_id == market_id, DecisionRecord.resolved.is_(False))
            .order_by(DecisionRecord.timestamp_decision.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def attach_resolution(
        self, record: DecisionRecord, *, official_outcome: FavoredSide, resolved_at: datetime
    ) -> DecisionRecord:
        """Única operación de "actualización" permitida: nunca toca la
        predicción original, solo adjunta el resultado oficial y el estado
        derivado frente a él (sección 38)."""

        record.resolved = True
        record.official_outcome = official_outcome.value
        record.resolved_at = resolved_at
        record.resolution_status = classify_resolution(
            outcome=record.outcome,
            favored_side=record.favored_side,
            official_outcome=official_outcome,
        )
        await self._session.flush()
        return record

    async def list_history(
        self,
        *,
        market_ticker: str | None = None,
        resolution_status: ResolutionStatus | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[tuple[DecisionRecord, Market]]:
        """Historial paginado y filtrable entre todos los mercados (sección 38).

        Los filtros se aplican como cláusulas `WHERE` sobre columnas indexadas
        (`resolution_status`, `timestamp_decision`, `market.external_ticker`),
        no recorriendo todo el historial en Python."""

        stmt = (
            select(DecisionRecord, Market)
            .join(Market, DecisionRecord.market_id == Market.id)
            .order_by(DecisionRecord.timestamp_decision.desc(), DecisionRecord.id.desc())
            .limit(limit)
            .offset(offset)
        )
        if market_ticker is not None:
            stmt = stmt.where(Market.external_ticker == market_ticker)
        if resolution_status is not None:
            stmt = stmt.where(DecisionRecord.resolution_status == resolution_status)
        if since is not None:
            stmt = stmt.where(DecisionRecord.timestamp_decision >= since)
        if until is not None:
            stmt = stmt.where(DecisionRecord.timestamp_decision <= until)

        result = await self._session.execute(stmt)
        return [(record, market) for record, market in result.all()]

    async def list_resolved_with_probability(self, limit: int = 5000) -> list[DecisionRecord]:
        """Registros resueltos con una probabilidad estimada real (fase 7,
        `EvaluationMetricsService`) — hoy siempre vacío porque
        `NoChampionModel` nunca produce una probabilidad, pero el camino ya
        existe para cuando la fase 8 introduzca un modelo real."""

        result = await self._session.execute(
            select(DecisionRecord)
            .where(
                DecisionRecord.resolved.is_(True),
                DecisionRecord.probability_estimated.is_not(None),
            )
            .order_by(DecisionRecord.timestamp_decision.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
