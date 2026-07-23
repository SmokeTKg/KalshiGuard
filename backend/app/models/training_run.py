"""Tabla `training_runs` (sección 14.12): una fila por ejecución del pipeline
de entrenamiento (sección 22), reproducible y auditable."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.types import UTCDateTime


class TrainingRun(Base):
    __tablename__ = "training_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    dataset_version: Mapped[str] = mapped_column(String(64))
    dataset_size: Mapped[int] = mapped_column(default=0)
    time_window: Mapped[dict[str, Any]] = mapped_column(JSON)
    temporal_split: Mapped[dict[str, Any]] = mapped_column(JSON)

    algorithm: Mapped[str] = mapped_column(String(64))
    config: Mapped[dict[str, Any]] = mapped_column(JSON)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    artifacts: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    status: Mapped[str] = mapped_column(String(32))
    errors: Mapped[list[str]] = mapped_column(JSON, default=list)
