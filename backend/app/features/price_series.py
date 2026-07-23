"""Serie de precios normalizada, punto de entrada compartido por las variables
de Bitcoin (sección 16). Independiente de si el precio viene de ticks o de
velas — cada variable solo necesita una lista de `(instante, precio)`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.models.binance_tick import BinanceTick
from app.models.candle import Candle


@dataclass(frozen=True)
class PricePoint:
    timestamp: datetime
    price: Decimal


class TemporalLeakError(ValueError):
    """Se lanza si una serie de precios contiene un punto posterior a `as_of`
    (sección 20.4: "Prevención de fuga"). Nunca debe ocurrir si el llamador usó
    los repositorios correctamente (que ya filtran por `before=as_of`); esta
    comprobación es una segunda barrera, no la única."""


def ensure_no_future_data(points: list[PricePoint], as_of: datetime) -> None:
    for point in points:
        if point.timestamp > as_of:
            raise TemporalLeakError(
                f"Punto de precio en {point.timestamp.isoformat()} es posterior "
                f"al instante de decisión {as_of.isoformat()}."
            )


def ticks_to_price_points(ticks: list[BinanceTick]) -> list[PricePoint]:
    """Usa el punto medio (bid+ask)/2 de cada tick como precio representativo."""

    points = [
        PricePoint(timestamp=tick.received_timestamp, price=(tick.bid + tick.ask) / 2)
        for tick in ticks
    ]
    return sorted(points, key=lambda p: p.timestamp)


def candles_to_price_points(candles: list[Candle]) -> list[PricePoint]:
    """Usa el precio de cierre de cada vela."""

    points = [PricePoint(timestamp=candle.open_time, price=candle.close) for candle in candles]
    return sorted(points, key=lambda p: p.timestamp)
