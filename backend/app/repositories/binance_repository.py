"""Repositorio de datos de Binance: ticks, instantáneas del libro y velas
(secciones 14.4, 14.5, 14.6, 14.7)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.binance_orderbook import LocalOrderBook
from app.models.binance_orderbook import BinanceOrderbookLevel, BinanceOrderbookSnapshot
from app.models.binance_tick import BinanceTick
from app.models.candle import Candle

DEFAULT_LEVELS_PERSISTED = 10


class BinanceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record_tick(
        self,
        *,
        symbol: str,
        received_timestamp: datetime,
        bid: Decimal,
        ask: Decimal,
        bid_qty: Decimal = Decimal(0),
        ask_qty: Decimal = Decimal(0),
        last_price: Decimal | None = None,
        provider_timestamp: datetime | None = None,
        external_id: str | None = None,
    ) -> BinanceTick:
        tick = BinanceTick(
            symbol=symbol,
            provider_timestamp=provider_timestamp,
            received_timestamp=received_timestamp,
            last_price=last_price,
            bid=bid,
            ask=ask,
            bid_qty=bid_qty,
            ask_qty=ask_qty,
            external_id=external_id,
        )
        self._session.add(tick)
        await self._session.flush()
        return tick

    async def record_orderbook_snapshot(
        self,
        book: LocalOrderBook,
        timestamp: datetime,
        levels_persisted: int = DEFAULT_LEVELS_PERSISTED,
    ) -> BinanceOrderbookSnapshot:
        """Persiste el estado actual de un `LocalOrderBook` reconstruido en memoria
        (fase 3) — sección 10: "No mantengas el historial crítico únicamente en
        memoria"."""

        best_bid = book.best_bid
        best_ask = book.best_ask
        mid_price = None
        spread = None
        if best_bid is not None and best_ask is not None:
            mid_price = (best_bid[0] + best_ask[0]) / 2
            spread = best_ask[0] - best_bid[0]

        aggregated_depth = sum(book.bids.values(), Decimal(0)) + sum(book.asks.values(), Decimal(0))

        snapshot = BinanceOrderbookSnapshot(
            symbol=book.symbol,
            timestamp=timestamp,
            update_id=book.last_update_id or 0,
            mid_price=mid_price,
            spread=spread,
            aggregated_depth=aggregated_depth,
            continuity_status=book.state,
        )
        self._session.add(snapshot)
        await self._session.flush()

        sorted_bids = sorted(book.bids.items(), key=lambda item: item[0], reverse=True)
        sorted_asks = sorted(book.asks.items(), key=lambda item: item[0])
        self._add_levels(snapshot.id, "BID", sorted_bids[:levels_persisted], mid_price)
        self._add_levels(snapshot.id, "ASK", sorted_asks[:levels_persisted], mid_price)
        await self._session.flush()
        return snapshot

    def _add_levels(
        self,
        snapshot_id: int,
        side: str,
        levels: list[tuple[Decimal, Decimal]],
        mid_price: Decimal | None,
    ) -> None:
        cumulative = Decimal(0)
        for rank, (price, quantity) in enumerate(levels, start=1):
            cumulative += quantity
            distance_bps = None
            if mid_price and mid_price != 0:
                distance_bps = ((price - mid_price) / mid_price) * Decimal(10_000)
            self._session.add(
                BinanceOrderbookLevel(
                    snapshot_id=snapshot_id,
                    side=side,
                    price=price,
                    quantity=quantity,
                    level=rank,
                    distance_bps=distance_bps,
                    cumulative=cumulative,
                )
            )

    async def record_candle(
        self,
        *,
        provider: str,
        symbol: str,
        interval: str,
        raw_kline: list[Any],
        is_final: bool = True,
    ) -> Candle:
        """`raw_kline` es la lista cruda de `GET /api/v3/klines` (sección 9.2).

        Idempotente: si ya existe una vela para (provider, symbol, interval,
        open_time) la actualiza en vez de duplicarla — necesario porque la
        última vela de una ventana de sondeo normalmente todavía no cerró
        (`is_final=False`) y se irá refinando en sondeos sucesivos.
        """

        open_time_ms, open_, high, low, close, volume = raw_kline[0:6]
        trade_count = raw_kline[8] if len(raw_kline) > 8 else None
        open_time = datetime.fromtimestamp(open_time_ms / 1000, tz=UTC)

        existing = await self._session.execute(
            select(Candle).where(
                Candle.provider == provider,
                Candle.symbol == symbol,
                Candle.interval == interval,
                Candle.open_time == open_time,
            )
        )
        candle = existing.scalar_one_or_none()
        if candle is None:
            candle = Candle(
                provider=provider, symbol=symbol, interval=interval, open_time=open_time
            )
            self._session.add(candle)

        candle.open = Decimal(str(open_))
        candle.high = Decimal(str(high))
        candle.low = Decimal(str(low))
        candle.close = Decimal(str(close))
        candle.volume = Decimal(str(volume))
        candle.trade_count = trade_count
        candle.is_final = is_final

        await self._session.flush()
        return candle

    async def list_recent_candles(
        self, *, provider: str, symbol: str, interval: str, before: datetime, limit: int = 200
    ) -> list[Candle]:
        """Velas con `open_time <= before`, más recientes primero. El límite
        superior explícito es la protección contra fuga temporal (sección 20.4):
        el llamador nunca puede recibir una vela posterior al instante de decisión."""

        result = await self._session.execute(
            select(Candle)
            .where(
                Candle.provider == provider,
                Candle.symbol == symbol,
                Candle.interval == interval,
                Candle.open_time <= before,
            )
            .order_by(Candle.open_time.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def latest_tick(self, *, symbol: str) -> BinanceTick | None:
        result = await self._session.execute(
            select(BinanceTick)
            .where(BinanceTick.symbol == symbol)
            .order_by(BinanceTick.received_timestamp.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_recent_ticks(
        self, *, symbol: str, before: datetime, limit: int = 500
    ) -> list[BinanceTick]:
        """Ticks con `received_timestamp <= before`, más recientes primero."""

        result = await self._session.execute(
            select(BinanceTick)
            .where(BinanceTick.symbol == symbol, BinanceTick.received_timestamp <= before)
            .order_by(BinanceTick.received_timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
