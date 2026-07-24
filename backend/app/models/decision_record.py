"""Tabla `decision_records` (sección 14.9). Inmutable: una vez creado, un
registro nunca se modifica salvo para adjuntar la resolución oficial
(sección 30 y fase 7) en sus campos `resolved`/`official_outcome`/
`resolved_at` — la predicción original (probabilidad, razones, riesgo) nunca
cambia."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import JSON, Boolean, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.domain.enums import (
    DataQualityLevel,
    FavoredSide,
    OperationalOutcome,
    PriceDirection,
    ResolutionStatus,
    RiskLevel,
)
from app.models.base import Base
from app.models.types import UTCDateTime


class DecisionRecord(Base):
    __tablename__ = "decision_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    timestamp_decision: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)

    direction: Mapped[PriceDirection | None] = mapped_column(
        sa.Enum(PriceDirection, native_enum=False, length=8), nullable=True
    )
    favored_side: Mapped[FavoredSide | None] = mapped_column(
        sa.Enum(FavoredSide, native_enum=False, length=8), nullable=True
    )
    outcome: Mapped[OperationalOutcome] = mapped_column(
        sa.Enum(OperationalOutcome, native_enum=False, length=32)
    )

    probability_estimated: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    probability_market: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    edge_points: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    interval_lower: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    interval_upper: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    uncertainty: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)

    risk: Mapped[RiskLevel] = mapped_column(sa.Enum(RiskLevel, native_enum=False, length=16))
    data_quality: Mapped[DataQualityLevel] = mapped_column(
        sa.Enum(DataQualityLevel, native_enum=False, length=16)
    )
    reasons: Mapped[list[str]] = mapped_column(JSON)

    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    feature_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    effective_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    time_remaining_seconds: Mapped[int | None] = mapped_column(nullable=True)

    # Arquitectura de dos niveles: "MOTOR_INICIAL" o "MODELO_CAMPEON" (`NULL`
    # para filas anteriores a esta columna, cuyo origen real no se puede
    # reconstruir con certeza sin inventar un valor). `operable` es una
    # función pura de `outcome` (SUBE o BAJA) — se persiste para que el
    # historial y el entrenamiento no tengan que repetir esa regla.
    decision_origin: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    operable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    official_outcome: Mapped[str | None] = mapped_column(String(8), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # Siempre tiene un valor (por defecto PENDING) para que filtrar por estado
    # en `GET /decisions/history` (sección 38) sea un WHERE indexado, no un
    # recorrido de todo el historial en Python (sección 20-ish: "el cálculo no
    # debe depender de procesar todo el historial en cada solicitud").
    resolution_status: Mapped[ResolutionStatus] = mapped_column(
        sa.Enum(ResolutionStatus, native_enum=False, length=16),
        default=ResolutionStatus.PENDING,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=func.now())
