"""Reconstrucción del libro de órdenes local de Binance (secciones 9.2 y 10).

Sigue el procedimiento oficial documentado en
developers.binance.com/docs/binance-spot-api-docs/web-socket-streams
(verificado el 2026-07-22):

1. Abrir el stream de diferencias (`<symbol>@depth`) y almacenar en búfer los
   eventos que lleguen antes de tener una instantánea.
2. Pedir una instantánea vía `GET /api/v3/depth`.
3. Descartar del búfer cualquier evento cuyo `u` (final_update_id) sea menor o
   igual que el `lastUpdateId` de la instantánea.
4. El primer evento a aplicar debe cumplir `U <= lastUpdateId + 1 <= u`.
5. Cada evento siguiente debe tener `U == u_anterior + 1`; si no, hay un hueco
   y el libro no debe seguir usándose hasta resincronizar desde cero.

La orquestación en vivo (cuándo pedir la instantánea, cuándo reconectar el
WebSocket) vive en la capa de ingesta (fase 4); este módulo solo modela el
protocolo y es probado de forma aislada con eventos sintéticos y reales.
"""

from __future__ import annotations

import enum
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.config import get_settings
from app.security.readonly_websocket_client import Connector, ReadOnlyWebSocketClient


@dataclass(frozen=True)
class DepthUpdateEvent:
    event_time_ms: int
    symbol: str
    first_update_id: int
    final_update_id: int
    bids: tuple[tuple[Decimal, Decimal], ...]
    asks: tuple[tuple[Decimal, Decimal], ...]

    @classmethod
    def from_raw(cls, payload: dict[str, Any]) -> DepthUpdateEvent:
        return cls(
            event_time_ms=payload["E"],
            symbol=payload["s"],
            first_update_id=payload["U"],
            final_update_id=payload["u"],
            bids=tuple((Decimal(p), Decimal(q)) for p, q in payload.get("b", [])),
            asks=tuple((Decimal(p), Decimal(q)) for p, q in payload.get("a", [])),
        )


class OrderBookSyncState(enum.StrEnum):
    AWAITING_SNAPSHOT = "AWAITING_SNAPSHOT"
    SYNCHRONIZED = "SYNCHRONIZED"
    GAP_DETECTED = "GAP_DETECTED"


class LocalOrderBook:
    """Libro de órdenes local para un símbolo, con validación de continuidad."""

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol
        self.bids: dict[Decimal, Decimal] = {}
        self.asks: dict[Decimal, Decimal] = {}
        self.last_update_id: int | None = None
        self.state = OrderBookSyncState.AWAITING_SNAPSHOT
        self._buffer: list[DepthUpdateEvent] = []
        self._awaiting_first_post_snapshot_event = False

    def buffer_event(self, event: DepthUpdateEvent) -> None:
        self._buffer.append(event)

    def load_snapshot(
        self,
        last_update_id: int,
        bids: list[tuple[Decimal, Decimal]],
        asks: list[tuple[Decimal, Decimal]],
    ) -> None:
        self.last_update_id = last_update_id
        self.bids = {price: qty for price, qty in bids if qty > 0}
        self.asks = {price: qty for price, qty in asks if qty > 0}
        self.state = OrderBookSyncState.SYNCHRONIZED
        self._awaiting_first_post_snapshot_event = True

        buffered = sorted(self._buffer, key=lambda e: e.first_update_id)
        self._buffer.clear()
        for event in buffered:
            self._process(event)
            if self.state == OrderBookSyncState.GAP_DETECTED:
                return

    def apply_event(self, event: DepthUpdateEvent) -> OrderBookSyncState:
        if self.last_update_id is None:
            self.buffer_event(event)
            return self.state
        if self.state == OrderBookSyncState.GAP_DETECTED:
            # No continuar con un libro inconsistente (sección 10): se ignora
            # todo evento nuevo hasta que se llame a reset_for_resync().
            return self.state
        self._process(event)
        return self.state

    def reset_for_resync(self) -> None:
        self.bids.clear()
        self.asks.clear()
        self.last_update_id = None
        self.state = OrderBookSyncState.AWAITING_SNAPSHOT
        self._awaiting_first_post_snapshot_event = False
        self._buffer.clear()

    @property
    def best_bid(self) -> tuple[Decimal, Decimal] | None:
        if not self.bids:
            return None
        price = max(self.bids)
        return price, self.bids[price]

    @property
    def best_ask(self) -> tuple[Decimal, Decimal] | None:
        if not self.asks:
            return None
        price = min(self.asks)
        return price, self.asks[price]

    def _process(self, event: DepthUpdateEvent) -> None:
        assert self.last_update_id is not None
        if event.final_update_id <= self.last_update_id:
            return  # evento anterior a nuestro estado actual: se descarta

        if self._awaiting_first_post_snapshot_event:
            if not (event.first_update_id <= self.last_update_id + 1 <= event.final_update_id):
                self.state = OrderBookSyncState.GAP_DETECTED
                return
            self._awaiting_first_post_snapshot_event = False
        elif event.first_update_id != self.last_update_id + 1:
            self.state = OrderBookSyncState.GAP_DETECTED
            return

        for price, qty in event.bids:
            self._set_level(self.bids, price, qty)
        for price, qty in event.asks:
            self._set_level(self.asks, price, qty)
        self.last_update_id = event.final_update_id
        self.state = OrderBookSyncState.SYNCHRONIZED

    @staticmethod
    def _set_level(book: dict[Decimal, Decimal], price: Decimal, qty: Decimal) -> None:
        if qty == 0:
            book.pop(price, None)
        else:
            book[price] = qty


async def subscribe_diff_depth(
    symbol: str,
    update_speed_ms: int = 100,
    ws_base_url: str | None = None,
    connector: Connector | None = None,
) -> AsyncIterator[DepthUpdateEvent]:
    """Se suscribe al stream público de diferencias de Binance y produce eventos.

    Usa la URL de "raw stream" (`/ws/<symbol>@depth@<velocidad>ms`), que empieza
    a emitir en cuanto se conecta — nunca se envía un mensaje de suscripción.
    """

    base = ws_base_url or get_settings().binance_ws_url
    stream_name = f"{symbol.lower()}@depth@{update_speed_ms}ms"
    url = f"{base}/ws/{stream_name}"
    async with ReadOnlyWebSocketClient(url, connector=connector) as client:
        async for raw_message in client:
            payload = json.loads(raw_message)
            yield DepthUpdateEvent.from_raw(payload)
