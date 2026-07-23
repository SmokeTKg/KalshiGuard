"""Tabla `binance_ticks` (sección 14.4).

Alimentada por sondeo de `GET /api/v3/ticker/bookTicker` (fase 3): KalshiGuard
todavía no consume el stream de operaciones agregadas de Binance (sección
9.2 "operaciones agregadas... si aportan valor" queda pendiente para cuando
las variables de flujo, sección 16.4, lo requieran).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class BinanceTick(Base):
    __tablename__ = "binance_ticks"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    provider_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    received_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    bid: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    ask: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    bid_qty: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=0)
    ask_qty: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=0)
    external_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
