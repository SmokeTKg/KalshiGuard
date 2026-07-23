"""Repositorio de `DriftEvent` (sección 25: "registra la causa")."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import DriftSeverity
from app.models.drift_event import DriftEvent


class DriftEventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        detected_at: datetime,
        signal: str,
        severity: DriftSeverity,
        message: str,
        context: dict[str, Any] | None = None,
    ) -> DriftEvent:
        event = DriftEvent(
            detected_at=detected_at,
            signal=signal,
            severity=severity,
            message=message,
            context=context,
        )
        self._session.add(event)
        await self._session.flush()
        return event

    async def list_recent(self, limit: int = 50) -> list[DriftEvent]:
        result = await self._session.execute(
            select(DriftEvent).order_by(DriftEvent.detected_at.desc()).limit(limit)
        )
        return list(result.scalars().all())
