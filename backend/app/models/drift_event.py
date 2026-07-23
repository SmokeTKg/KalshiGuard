"""Tabla `drift_events` (sección 25): registro de auditoría de cada señal de
deriva detectada, distinto de `data_quality_events` (sección 14.14, por
fuente de datos) — la deriva es un concepto de nivel de sistema/modelo, no de
un proveedor concreto."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import DriftSeverity
from app.models.base import Base
from app.models.types import UTCDateTime


class DriftEvent(Base):
    __tablename__ = "drift_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    detected_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    signal: Mapped[str] = mapped_column(String(64))
    severity: Mapped[DriftSeverity] = mapped_column(
        sa.Enum(DriftSeverity, native_enum=False, length=16), index=True
    )
    message: Mapped[str] = mapped_column(String(1024))
    context: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
