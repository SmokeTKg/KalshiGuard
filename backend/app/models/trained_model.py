"""Registro de modelos campeón/retador (sección 24). Una fila por versión de
modelo entrenada; nunca se borra (se retira, sección 24: "mantén reversión
inmediata al modelo anterior") — el historial completo de promociones queda
disponible para auditoría."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.domain.enums import ModelStatus
from app.models.base import Base
from app.models.types import UTCDateTime


class TrainedModel(Base):
    __tablename__ = "trained_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    algorithm: Mapped[str] = mapped_column(String(64))
    training_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("training_runs.id"), nullable=True
    )

    status: Mapped[ModelStatus] = mapped_column(
        sa.Enum(ModelStatus, native_enum=False, length=32), index=True
    )
    feature_names: Mapped[list[str]] = mapped_column(JSON)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON)

    artifact_path: Mapped[str] = mapped_column(String(512))
    artifact_hash: Mapped[str] = mapped_column(String(64))

    promoted_from_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approval_reason: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    trained_at: Mapped[datetime] = mapped_column(UTCDateTime())
    promoted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=func.now())
