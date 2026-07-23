"""Tablas `binance_orderbook_snapshots` y `binance_orderbook_levels` (14.5, 14.6)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.clients.binance_orderbook import OrderBookSyncState
from app.models.base import Base
from app.models.types import UTCDateTime


class BinanceOrderbookSnapshot(Base):
    __tablename__ = "binance_orderbook_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime())
    update_id: Mapped[int] = mapped_column(sa.BigInteger)
    mid_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    spread: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    aggregated_depth: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=0)
    continuity_status: Mapped[OrderBookSyncState] = mapped_column(
        sa.Enum(OrderBookSyncState, native_enum=False, length=32)
    )


class BinanceOrderbookLevel(Base):
    __tablename__ = "binance_orderbook_levels"

    id: Mapped[int] = mapped_column(primary_key=True)
    snapshot_id: Mapped[int] = mapped_column(
        ForeignKey("binance_orderbook_snapshots.id"), index=True
    )
    side: Mapped[str] = mapped_column(String(4))  # "BID" o "ASK"
    price: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    level: Mapped[int] = mapped_column()
    distance_bps: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    cumulative: Mapped[Decimal] = mapped_column(Numeric(18, 8))
