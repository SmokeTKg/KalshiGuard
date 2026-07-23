"""Tabla `markets` (sección 14.1). Un registro por mercado externo de Kalshi."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import JSON, DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.models.base import Base


class Market(Base):
    __tablename__ = "markets"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), default="kalshi")
    external_ticker: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    series_ticker: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(512))
    subtitle: Mapped[str] = mapped_column(String(512), default="")
    rules_text: Mapped[str] = mapped_column(String(4096), default="")
    status: Mapped[MarketStatus] = mapped_column(
        sa.Enum(MarketStatus, native_enum=False, length=32)
    )
    asset: Mapped[str] = mapped_column(String(32))
    open_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    close_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_source: Mapped[str] = mapped_column(String(512), default="")

    threshold: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    threshold_high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    comparator: Mapped[Comparator | None] = mapped_column(
        sa.Enum(Comparator, native_enum=False, length=32), nullable=True
    )
    event_type: Mapped[EventType] = mapped_column(sa.Enum(EventType, native_enum=False, length=48))
    compatibility: Mapped[MarketCompatibility] = mapped_column(
        sa.Enum(MarketCompatibility, native_enum=False, length=32)
    )
    incompatibility_reason: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    interpretation_confidence: Mapped[float] = mapped_column(default=0.0)

    # Instantánea de NormalizedMarket (sección 14.1: "representación semántica").
    semantic_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
