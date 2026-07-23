"""Repositorio de `DataQualityEvent` (sección 14.14)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import DataQualityEventType, RiskLevel
from app.models.data_quality_event import DataQualityEvent


class DataQualityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def open_event(
        self,
        *,
        source: str,
        event_type: DataQualityEventType,
        severity: RiskLevel,
        started_at: datetime,
        message: str,
        context: dict[str, Any] | None = None,
    ) -> DataQualityEvent:
        event = DataQualityEvent(
            source=source,
            event_type=event_type,
            severity=severity,
            started_at=started_at,
            message=message,
            context=context,
            resolved=False,
        )
        self._session.add(event)
        await self._session.flush()
        return event

    async def resolve_open_events(
        self, *, source: str, event_type: DataQualityEventType, ended_at: datetime
    ) -> int:
        """Marca como resueltos los incidentes abiertos de este tipo/fuente.
        Devuelve cuántos se resolvieron."""

        result = await self._session.execute(
            select(DataQualityEvent).where(
                DataQualityEvent.source == source,
                DataQualityEvent.event_type == event_type,
                DataQualityEvent.resolved.is_(False),
            )
        )
        events = list(result.scalars().all())
        for event in events:
            event.resolved = True
            event.ended_at = ended_at
        if events:
            await self._session.flush()
        return len(events)

    async def has_open_event(self, *, source: str, event_type: DataQualityEventType) -> bool:
        result = await self._session.execute(
            select(DataQualityEvent).where(
                DataQualityEvent.source == source,
                DataQualityEvent.event_type == event_type,
                DataQualityEvent.resolved.is_(False),
            )
        )
        return result.scalar_one_or_none() is not None
