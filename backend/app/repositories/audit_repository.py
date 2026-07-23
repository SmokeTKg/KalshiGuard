"""Repositorio de `AuditEvent` (sección 14.15)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_event import AuditEvent


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        component: str,
        action: str,
        result: str,
        version: str | None = None,
        context: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        timestamp: datetime | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            timestamp=timestamp or datetime.now(UTC),
            component=component,
            action=action,
            version=version,
            result=result,
            context=context,
            correlation_id=correlation_id,
        )
        self._session.add(event)
        await self._session.flush()
        return event
