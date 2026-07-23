"""Tabla `market_snapshots` (sección 14.2): observaciones sucesivas de un mercado."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.types import UTCDateTime


class MarketSnapshot(Base):
    __tablename__ = "market_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True)
    provider_timestamp: Mapped[datetime] = mapped_column(UTCDateTime())
    received_timestamp: Mapped[datetime] = mapped_column(UTCDateTime())

    yes_bid: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    yes_ask: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    no_bid: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    no_ask: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    yes_bid_size: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    yes_ask_size: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    last_price: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    volume: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    open_interest: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)

    # Derivados en el momento de persistir, no recalculados en cada lectura.
    spread: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    # Solo profundidad de un nivel: Kalshi no expone el libro completo sin
    # autenticación (docs/LIMITACIONES.md). depth = yes_bid_size + yes_ask_size.
    depth: Mapped[Decimal] = mapped_column(Numeric(18, 2))

    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
