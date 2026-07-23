"""Ingesta de datos de Binance: ticks y libro de órdenes local (secciones 9.2, 43).

`refresh_orderbook_snapshot` resincroniza el libro local desde una instantánea
REST y lo persiste — suficiente para un ciclo de sondeo periódico. Cuando un
consumidor de WebSocket en vivo (`subscribe_diff_depth`, fase 3) esté conectado
en un proceso de larga duración, debe llamar a `apply_diff_event` por cada
evento recibido; si detecta un hueco, este servicio expone `order_book.state`
para que el llamador decida resincronizar con `refresh_orderbook_snapshot`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from app.clients.binance_client import DEFAULT_SYMBOL, BinanceClient
from app.clients.binance_orderbook import DepthUpdateEvent, LocalOrderBook, OrderBookSyncState
from app.models.binance_orderbook import BinanceOrderbookSnapshot
from app.models.binance_tick import BinanceTick
from app.repositories.binance_repository import BinanceRepository


class BinanceIngestionService:
    def __init__(
        self,
        binance_client: BinanceClient,
        repository: BinanceRepository,
        symbol: str = DEFAULT_SYMBOL,
    ) -> None:
        self._client = binance_client
        self._repository = repository
        self._symbol = symbol
        self._book = LocalOrderBook(symbol)

    @property
    def order_book(self) -> LocalOrderBook:
        return self._book

    async def poll_tick(self) -> BinanceTick:
        data = await self._client.get_book_ticker(self._symbol)
        return await self._repository.record_tick(
            symbol=self._symbol,
            received_timestamp=datetime.now(UTC),
            bid=data["bid_price"],
            ask=data["ask_price"],
            bid_qty=data["bid_qty"],
            ask_qty=data["ask_qty"],
        )

    async def refresh_orderbook_snapshot(self, limit: int = 100) -> BinanceOrderbookSnapshot:
        raw_snapshot = await self._client.get_order_book_snapshot(self._symbol, limit=limit)
        bids = [(Decimal(p), Decimal(q)) for p, q in raw_snapshot["bids"]]
        asks = [(Decimal(p), Decimal(q)) for p, q in raw_snapshot["asks"]]

        self._book.reset_for_resync()
        self._book.load_snapshot(raw_snapshot["lastUpdateId"], bids, asks)

        return await self._repository.record_orderbook_snapshot(self._book, datetime.now(UTC))

    def apply_diff_event(self, event: DepthUpdateEvent) -> OrderBookSyncState:
        return self._book.apply_event(event)
