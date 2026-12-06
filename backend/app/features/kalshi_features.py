"""Variables de mercado de Kalshi (sección 18 de la especificación).

Limitación real (ver `docs/LIMITACIONES.md`): Kalshi no expone el libro de
órdenes completo sin autenticación, así que la "profundidad" aquí es de un
solo nivel (mejor compra/venta), no un libro multinivel como en Binance.

Para la velocidad de cambio de precio y la volatilidad de la probabilidad de
Kalshi se reutilizan las mismas funciones estadísticas genéricas de
`bitcoin_price_features` sobre una serie de precios derivada del punto medio
de SÍ — la matemática de una ventana de retornos es la misma sea cual sea el
activo subyacente.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from app.features.price_series import PricePoint
from app.models.market_snapshot import MarketSnapshot


def yes_mid_price(snapshot: MarketSnapshot) -> Decimal:
    return (snapshot.yes_bid + snapshot.yes_ask) / 2


def no_mid_price(snapshot: MarketSnapshot) -> Decimal:
    return (snapshot.no_bid + snapshot.no_ask) / 2


def compute_spread(snapshot: MarketSnapshot) -> Decimal:
    return snapshot.yes_ask - snapshot.yes_bid


def compute_single_level_depth(snapshot: MarketSnapshot) -> Decimal:
    return snapshot.yes_bid_size + snapshot.yes_ask_size


def compute_yes_no_consistency_gap(snapshot: MarketSnapshot) -> Decimal:
    """|mid(SÍ) + mid(NO) - 1|. Cerca de 0 en un mercado eficiente y sin fricción;
    valores más altos indican fricción de precios entre los dos lados
    (comisiones implícitas, iliquidez, o un desajuste momentáneo)."""

    return abs(yes_mid_price(snapshot) + no_mid_price(snapshot) - 1)


def compute_distance_to_extremes(snapshot: MarketSnapshot) -> Decimal:
    """Qué tan cerca está la probabilidad implícita de 0 o de 1. Valores bajos
    significan que el mercado ya está muy seguro de un resultado — queda poco
    margen para que una señal nueva aporte información."""

    mid = yes_mid_price(snapshot)
    return min(mid, 1 - mid)


def compute_time_remaining_seconds(close_time: datetime | None, as_of: datetime) -> int | None:
    if close_time is None:
        return None
    return max(0, int((close_time - as_of).total_seconds()))


def snapshots_to_price_points(snapshots: list[MarketSnapshot]) -> list[PricePoint]:
    """Convierte una serie de cotizaciones de Kalshi en una serie de precios
    genérica (punto medio de SÍ), para reutilizar `compute_return`,
    `compute_realized_volatility`, etc. de `bitcoin_price_features`."""

    points = [
        PricePoint(timestamp=snapshot.provider_timestamp, price=yes_mid_price(snapshot))
        for snapshot in snapshots
    ]
    return sorted(points, key=lambda p: p.timestamp)
