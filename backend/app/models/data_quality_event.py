"""Tabla `data_quality_events` (sección 14.14), poblada por `DataQualityService`."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import JSON, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import DataQualityEventType, RiskLevel
from app.models.base import Base


class DataQualityEvent(Base):
    __tablename__ = "data_quality_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(32))  # "kalshi" o "binance"
    event_type: Mapped[DataQualityEventType] = mapped_column(
        sa.Enum(DataQualityEventType, native_enum=False, length=32)
    )
    severity: Mapped[RiskLevel] = mapped_column(sa.Enum(RiskLevel, native_enum=False, length=16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    message: Mapped[str] = mapped_column(String(1024))
    context: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
