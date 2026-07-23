"""Variables de precio, retorno y volatilidad de Bitcoin (sección 16.1, 16.2).

Todas las funciones reciben una serie de precios ya acotada (ver
`price_series.py`) y un instante `as_of` explícito; ninguna consulta datos por
su cuenta, así que no hay forma de que usen información posterior al momento
de decisión sin que el llamador se lo entregue por error (y en ese caso,
`ensure_no_future_data` lo detecta).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from app.features.price_series import PricePoint, ensure_no_future_data
from app.models.candle import Candle

STANDARD_RETURN_WINDOWS_SECONDS: dict[str, int] = {
    "5s": 5,
    "15s": 15,
    "30s": 30,
    "1m": 60,
    "3m": 180,
    "5m": 300,
    "15m": 900,
}


def _price_at_or_before(points: list[PricePoint], target: datetime) -> PricePoint | None:
    candidates = [p for p in points if p.timestamp <= target]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.timestamp)


def _points_within_window(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> list[PricePoint]:
    start = as_of - timedelta(seconds=window_seconds)
    return [p for p in points if start <= p.timestamp <= as_of]


def compute_return(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> Decimal | None:
    """Retorno simple (p_ahora - p_antes) / p_antes sobre una ventana."""

    ensure_no_future_data(points, as_of)
    now_point = _price_at_or_before(points, as_of)
    if now_point is None:
        return None
    before_point = _price_at_or_before(points, as_of - timedelta(seconds=window_seconds))
    if before_point is None or before_point.price == 0:
        return None
    return (now_point.price - before_point.price) / before_point.price


def compute_log_return(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> Decimal | None:
    ensure_no_future_data(points, as_of)
    now_point = _price_at_or_before(points, as_of)
    if now_point is None or now_point.price <= 0:
        return None
    before_point = _price_at_or_before(points, as_of - timedelta(seconds=window_seconds))
    if before_point is None or before_point.price <= 0:
        return None
    return (now_point.price / before_point.price).ln()


def compute_all_standard_returns(
    points: list[PricePoint], as_of: datetime
) -> dict[str, Decimal | None]:
    return {
        label: compute_return(points, as_of, seconds)
        for label, seconds in STANDARD_RETURN_WINDOWS_SECONDS.items()
    }


def compute_realized_volatility(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> Decimal | None:
    """Desviación estándar (poblacional) de los retornos logarítmicos entre
    puntos consecutivos dentro de la ventana. `None` si hay menos de 3 puntos
    (no hay suficiente evidencia para una desviación con sentido)."""

    ensure_no_future_data(points, as_of)
    window_points = sorted(
        _points_within_window(points, as_of, window_seconds), key=lambda p: p.timestamp
    )
    if len(window_points) < 3:
        return None

    log_returns: list[Decimal] = []
    for previous, current in zip(window_points, window_points[1:], strict=False):
        if previous.price <= 0 or current.price <= 0:
            continue
        log_returns.append((current.price / previous.price).ln())
    if len(log_returns) < 2:
        return None

    mean = sum(log_returns, Decimal(0)) / len(log_returns)
    variance = sum(((r - mean) ** 2 for r in log_returns), Decimal(0)) / len(log_returns)
    return variance.sqrt()


def compute_moving_average(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> Decimal | None:
    ensure_no_future_data(points, as_of)
    window_points = _points_within_window(points, as_of, window_seconds)
    if not window_points:
        return None
    return sum((p.price for p in window_points), Decimal(0)) / len(window_points)


def compute_distance_from_moving_average(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> Decimal | None:
    """(precio_actual - media_móvil) / media_móvil."""

    ensure_no_future_data(points, as_of)
    now_point = _price_at_or_before(points, as_of)
    moving_average = compute_moving_average(points, as_of, window_seconds)
    if now_point is None or moving_average is None or moving_average == 0:
        return None
    return (now_point.price - moving_average) / moving_average


@dataclass(frozen=True)
class RangePosition:
    minimum: Decimal
    maximum: Decimal
    position: Decimal | None  # 0 = en el mínimo, 1 = en el máximo, None si min == max


def compute_range_position(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> RangePosition | None:
    ensure_no_future_data(points, as_of)
    now_point = _price_at_or_before(points, as_of)
    window_points = _points_within_window(points, as_of, window_seconds)
    if now_point is None or not window_points:
        return None
    minimum = min(p.price for p in window_points)
    maximum = max(p.price for p in window_points)
    if maximum == minimum:
        return RangePosition(minimum=minimum, maximum=maximum, position=None)
    position = (now_point.price - minimum) / (maximum - minimum)
    return RangePosition(minimum=minimum, maximum=maximum, position=position)


def compute_recent_slope(
    points: list[PricePoint], as_of: datetime, window_seconds: int
) -> Decimal | None:
    """Pendiente de una regresión lineal simple (precio vs. segundos
    transcurridos) dentro de la ventana. Unidades: precio por segundo."""

    ensure_no_future_data(points, as_of)
    window_points = sorted(
        _points_within_window(points, as_of, window_seconds), key=lambda p: p.timestamp
    )
    if len(window_points) < 2:
        return None

    origin = window_points[0].timestamp
    xs = [Decimal(str((p.timestamp - origin).total_seconds())) for p in window_points]
    ys = [p.price for p in window_points]
    n = Decimal(len(xs))

    mean_x = sum(xs, Decimal(0)) / n
    mean_y = sum(ys, Decimal(0)) / n

    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=False))
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        return None
    return numerator / denominator


def compute_true_range(candle: Candle, previous_close: Decimal | None) -> Decimal:
    """Rango verdadero de una vela: el mayor entre su propio rango y la distancia
    a su apertura respecto al cierre anterior (captura huecos entre velas)."""

    high_low = candle.high - candle.low
    if previous_close is None:
        return high_low
    return max(high_low, abs(candle.high - previous_close), abs(candle.low - previous_close))


def compute_candle_amplitude_pct(candle: Candle) -> Decimal | None:
    """Amplitud de la vela como fracción de su apertura: (high-low)/open."""

    if candle.open == 0:
        return None
    return (candle.high - candle.low) / candle.open


def compute_volatility_regime_ratio(
    points: list[PricePoint], as_of: datetime, short_window_seconds: int, long_window_seconds: int
) -> Decimal | None:
    """Relación entre volatilidad de una ventana corta y una larga (sección
    16.2). > 1 sugiere un régimen de volatilidad reciente elevada respecto al
    comportamiento habitual; < 1, un régimen inusualmente tranquilo."""

    short_vol = compute_realized_volatility(points, as_of, short_window_seconds)
    long_vol = compute_realized_volatility(points, as_of, long_window_seconds)
    if short_vol is None or long_vol is None or long_vol == 0:
        return None
    return short_vol / long_vol
