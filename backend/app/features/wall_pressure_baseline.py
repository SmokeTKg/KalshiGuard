"""Baseline conceptual de paredes del libro de órdenes (sección 17 de la especificación).

Reconstrucción propia e independiente, inspirada únicamente en la idea general
del experimento anterior (ver `docs/CONTEXTO_BOT_ANTERIOR.md`): en vez de una
distancia absoluta fija, usa el z-score del tamaño de cada nivel respecto a los
demás niveles del mismo lado, ponderado por su cercanía al precio medio.

Devuelve una puntuación entre -1 y 1 (positiva: presión ascendente; negativa:
presión descendente; cerca de cero: sin señal clara). Es un comparador, nunca
el modelo campeón por defecto (sección 21.1).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.features.orderbook_features import Level, OrderBookState

DEFAULT_MAX_DISTANCE_BPS = Decimal(200)


@dataclass(frozen=True)
class WallCandidate:
    side: str  # "BID" o "ASK"
    price: Decimal
    quantity: Decimal
    distance_bps: Decimal
    z_score: Decimal


def _z_scores(levels: tuple[Level, ...]) -> list[Decimal]:
    quantities = [qty for _, qty in levels]
    if len(quantities) < 2:
        return [Decimal(0) for _ in quantities]
    mean = sum(quantities, Decimal(0)) / len(quantities)
    variance = sum(((q - mean) ** 2 for q in quantities), Decimal(0)) / len(quantities)
    std = variance.sqrt()
    if std == 0:
        return [Decimal(0) for _ in quantities]
    return [(q - mean) / std for q in quantities]


def find_largest_wall(levels: tuple[Level, ...], mid: Decimal, side: str) -> WallCandidate | None:
    """La "pared" candidata de un lado: el nivel con mayor z-score de tamaño
    respecto a los demás niveles del mismo lado (no simplemente el más grande
    en términos absolutos, sección 17: "el tamaño visible no equivale
    necesariamente a intención" — pero un tamaño inusual relativo al resto del
    libro es al menos una señal más informativa que el tamaño en bruto)."""

    if not levels or mid == 0:
        return None
    z_scores = _z_scores(levels)
    best_index = max(range(len(levels)), key=lambda i: z_scores[i])
    price, quantity = levels[best_index]
    distance_bps = abs((price - mid) / mid) * Decimal(10_000)
    return WallCandidate(
        side=side,
        price=price,
        quantity=quantity,
        distance_bps=distance_bps,
        z_score=z_scores[best_index],
    )


def _wall_strength(wall: WallCandidate | None, max_distance_bps: Decimal) -> Decimal:
    if wall is None or wall.z_score <= 0 or wall.distance_bps > max_distance_bps:
        return Decimal(0)
    proximity_weight = (max_distance_bps - wall.distance_bps) / max_distance_bps
    # Normalización acotada del z-score a (0, 1) sin necesitar una tabla de
    # distribución normal: z / (1 + |z|).
    magnitude = wall.z_score / (1 + abs(wall.z_score))
    return magnitude * proximity_weight


def compute_wall_pressure_score(
    book: OrderBookState, max_distance_bps: Decimal = DEFAULT_MAX_DISTANCE_BPS
) -> Decimal:
    mid = book.mid_price
    if mid is None:
        return Decimal(0)

    bid_wall = find_largest_wall(book.bids, mid, "BID")
    ask_wall = find_largest_wall(book.asks, mid, "ASK")

    bid_strength = _wall_strength(bid_wall, max_distance_bps)
    ask_strength = _wall_strength(ask_wall, max_distance_bps)

    score = bid_strength - ask_strength
    return max(Decimal(-1), min(Decimal(1), score))


def compute_wall_persistence(
    books: list[OrderBookState], side: str, price_tolerance_bps: Decimal = Decimal(5)
) -> Decimal | None:
    """Fracción de instantáneas sucesivas en las que sigue existiendo una pared
    relevante (z-score > 0) dentro de `price_tolerance_bps` del precio de la
    primera pared detectada en la serie. `None` si ninguna instantánea tuvo
    una pared con la que empezar a medir persistencia."""

    if not books:
        return None

    reference: WallCandidate | None = None
    for book in books:
        mid = book.mid_price
        if mid is None:
            continue
        levels = book.bids if side == "BID" else book.asks
        wall = find_largest_wall(levels, mid, side)
        if wall is not None and wall.z_score > 0:
            reference = wall
            break

    if reference is None:
        return None

    matches = 0
    considered = 0
    for book in books:
        mid = book.mid_price
        if mid is None or mid == 0:
            continue
        considered += 1
        levels = book.bids if side == "BID" else book.asks
        wall = find_largest_wall(levels, mid, side)
        if wall is None or wall.z_score <= 0:
            continue
        distance_bps = abs((wall.price - reference.price) / reference.price) * Decimal(10_000)
        if distance_bps <= price_tolerance_bps:
            matches += 1

    if considered == 0:
        return None
    return Decimal(matches) / Decimal(considered)
