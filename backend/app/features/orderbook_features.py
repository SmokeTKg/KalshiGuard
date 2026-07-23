"""Variables del libro de órdenes de Binance (sección 16.3).

Operan sobre una instantánea ya ordenada (`OrderBookState`): bids de mayor a
menor precio, asks de menor a mayor. `LocalOrderBook` (fase 3) ya expone
`best_bid`/`best_ask`; `OrderBookState.from_local_book` construye el resto de
los niveles ordenados a partir de su estado en memoria.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.clients.binance_orderbook import LocalOrderBook

Level = tuple[Decimal, Decimal]  # (precio, cantidad)


@dataclass(frozen=True)
class OrderBookState:
    bids: tuple[Level, ...]  # mejor primero (precio descendente)
    asks: tuple[Level, ...]  # mejor primero (precio ascendente)

    @classmethod
    def from_local_book(cls, book: LocalOrderBook) -> OrderBookState:
        bids = tuple(sorted(book.bids.items(), key=lambda item: item[0], reverse=True))
        asks = tuple(sorted(book.asks.items(), key=lambda item: item[0]))
        return cls(bids=bids, asks=asks)

    @property
    def best_bid(self) -> Level | None:
        return self.bids[0] if self.bids else None

    @property
    def best_ask(self) -> Level | None:
        return self.asks[0] if self.asks else None

    @property
    def mid_price(self) -> Decimal | None:
        if self.best_bid is None or self.best_ask is None:
            return None
        return (self.best_bid[0] + self.best_ask[0]) / 2


def compute_spread_bps(book: OrderBookState) -> Decimal | None:
    if book.best_bid is None or book.best_ask is None:
        return None
    mid = book.mid_price
    if mid is None or mid == 0:
        return None
    return ((book.best_ask[0] - book.best_bid[0]) / mid) * Decimal(10_000)


def compute_depth(levels: tuple[Level, ...], max_levels: int | None = None) -> Decimal:
    selected = levels if max_levels is None else levels[:max_levels]
    return sum((qty for _, qty in selected), Decimal(0))


def compute_imbalance(book: OrderBookState, max_levels: int | None = None) -> Decimal | None:
    """(profundidad_compra - profundidad_venta) / (profundidad_compra + profundidad_venta).

    Positivo: más presión compradora. Negativo: más presión vendedora.
    """

    bid_depth = compute_depth(book.bids, max_levels)
    ask_depth = compute_depth(book.asks, max_levels)
    total = bid_depth + ask_depth
    if total == 0:
        return None
    return (bid_depth - ask_depth) / total


def compute_microprice(book: OrderBookState) -> Decimal | None:
    """Precio medio ponderado por la cantidad del lado contrario: si hay más
    cantidad en el ask, el microprecio se acerca al bid (y viceversa) — un
    estimador de hacia dónde presiona el desequilibrio inmediato del libro."""

    best_bid, best_ask = book.best_bid, book.best_ask
    if best_bid is None or best_ask is None:
        return None
    bid_price, bid_qty = best_bid
    ask_price, ask_qty = best_ask
    total_qty = bid_qty + ask_qty
    if total_qty == 0:
        return None
    return (bid_price * ask_qty + ask_price * bid_qty) / total_qty


def compute_microprice_distance_bps(book: OrderBookState) -> Decimal | None:
    microprice = compute_microprice(book)
    mid = book.mid_price
    if microprice is None or mid is None or mid == 0:
        return None
    return ((microprice - mid) / mid) * Decimal(10_000)


def compute_top_level_concentration(levels: tuple[Level, ...]) -> Decimal | None:
    """Qué fracción de la profundidad total de un lado está en su mejor nivel."""

    total = compute_depth(levels)
    if total == 0 or not levels:
        return None
    return levels[0][1] / total


def compute_liquidity_split(
    levels: tuple[Level, ...], mid: Decimal, threshold_bps: Decimal
) -> tuple[Decimal, Decimal] | None:
    """Divide la profundidad de un lado en (cercana, lejana) según su distancia
    en puntos básicos al precio medio. Útil para distinguir liquidez que
    reacciona rápido de liquidez "de fondo"."""

    if mid == 0:
        return None
    near = Decimal(0)
    far = Decimal(0)
    for price, qty in levels:
        distance_bps = abs((price - mid) / mid) * Decimal(10_000)
        if distance_bps <= threshold_bps:
            near += qty
        else:
            far += qty
    return near, far
