"""Variables cruzadas entre Bitcoin y el mercado de Kalshi (sección 19).

`compute_base_exceedance_probability` es la "probabilidad estadística base de
superar el umbral" que pide la sección 19: una referencia estadística bajo un
paseo aleatorio sin deriva (no asume que Bitcoin tienda a subir o bajar,
sección 4.3 "sin promesas") calibrada con la volatilidad realmente observada.
Es una referencia (comparable a la sección 21.1), nunca la predicción de un
modelo entrenado — eso llega en la fase 8.

No se implementan aquí "retraso aparente entre proveedores" ni "sensibilidad
del precio de Kalshi al subyacente" (requieren una regresión de correlación
cruzada entre dos series temporales independientes, sección 19): se documentan
como limitación conocida en `docs/LIMITACIONES.md` en vez de aproximarlas de
forma poco confiable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from statistics import NormalDist

from app.domain.enums import Comparator

_NORMAL = NormalDist()


@dataclass(frozen=True)
class ThresholdDistance:
    signed_distance: Decimal  # precio_actual - umbral (positivo = ya por encima)
    normalized_distance: Decimal | None  # signed_distance / (precio * volatilidad)
    distance_over_sqrt_time: Decimal | None


def compute_distance_to_threshold(current_price: Decimal, threshold: Decimal) -> Decimal:
    return current_price - threshold


def compute_threshold_distance(
    current_price: Decimal,
    threshold: Decimal,
    volatility_per_second: Decimal | None,
    time_remaining_seconds: int | None,
) -> ThresholdDistance:
    signed_distance = compute_distance_to_threshold(current_price, threshold)

    normalized_distance = None
    if volatility_per_second is not None and volatility_per_second > 0 and current_price > 0:
        normalized_distance = signed_distance / (current_price * volatility_per_second)

    distance_over_sqrt_time = None
    if time_remaining_seconds is not None and time_remaining_seconds > 0:
        sqrt_time = Decimal(str(math.sqrt(time_remaining_seconds)))
        distance_over_sqrt_time = signed_distance / sqrt_time

    return ThresholdDistance(
        signed_distance=signed_distance,
        normalized_distance=normalized_distance,
        distance_over_sqrt_time=distance_over_sqrt_time,
    )


def compute_base_exceedance_probability(
    current_price: Decimal,
    threshold: Decimal,
    volatility_per_second: Decimal,
    time_remaining_seconds: int,
    comparator: Comparator,
) -> Decimal | None:
    """P(precio_final > umbral) bajo un paseo aleatorio log-normal sin deriva,
    con volatilidad `volatility_per_second` (desviación estándar de retornos
    logarítmicos por segundo, ver `compute_realized_volatility`).

    Devuelve `None` cuando los datos de entrada no permiten un cálculo
    confiable (precio o umbral no positivos, sin tiempo restante, sin
    volatilidad observada, o un comparador que no es de umbral simple —
    `BETWEEN` necesitaría dos umbrales y no está implementado aquí).
    """

    if (
        current_price <= 0
        or threshold <= 0
        or time_remaining_seconds <= 0
        or volatility_per_second <= 0
        or comparator not in (Comparator.GREATER_THAN, Comparator.LESS_THAN)
    ):
        return None

    sigma_sqrt_t = float(volatility_per_second) * math.sqrt(time_remaining_seconds)
    if sigma_sqrt_t == 0:
        return None

    d = math.log(float(threshold) / float(current_price)) / sigma_sqrt_t
    probability_above = 1 - _NORMAL.cdf(d)

    if comparator == Comparator.GREATER_THAN:
        return Decimal(str(probability_above))
    return Decimal(str(1 - probability_above))


def compute_between_probability(
    current_price: Decimal,
    threshold_low: Decimal,
    threshold_high: Decimal,
    volatility_per_second: Decimal,
    time_remaining_seconds: int,
) -> Decimal | None:
    """P(umbral_bajo < precio_final < umbral_alto) bajo el mismo paseo
    aleatorio log-normal sin deriva que `compute_base_exceedance_probability`
    (misma referencia estadística, sin asumir que Bitcoin tienda a subir o
    bajar) — la probabilidad de terminar DENTRO de un rango en vez de por
    encima o por debajo de un único umbral. Necesario porque la mayoría de
    los mercados reales de Kalshi para Bitcoin son de rango (`Comparator.
    BETWEEN`, ej. "¿entre $74,000 y $74,500?"), no de umbral simple — sin
    esto, el motor inicial no podría calcular ninguna probabilidad para casi
    ningún mercado real en producción.

    Devuelve `None` en las mismas condiciones que la versión de umbral simple
    (precio, umbrales, volatilidad o tiempo restante no válidos), más cuando
    `threshold_high` no es estrictamente mayor que `threshold_low`."""

    if (
        current_price <= 0
        or threshold_low <= 0
        or threshold_high <= 0
        or threshold_high <= threshold_low
        or time_remaining_seconds <= 0
        or volatility_per_second <= 0
    ):
        return None

    sigma_sqrt_t = float(volatility_per_second) * math.sqrt(time_remaining_seconds)
    if sigma_sqrt_t == 0:
        return None

    d_low = math.log(float(threshold_low) / float(current_price)) / sigma_sqrt_t
    d_high = math.log(float(threshold_high) / float(current_price)) / sigma_sqrt_t
    probability_between = _NORMAL.cdf(d_high) - _NORMAL.cdf(d_low)
    return Decimal(str(max(0.0, min(1.0, probability_between))))


def compute_convergence_velocity(
    current_price: Decimal, threshold: Decimal, price_slope_per_second: Decimal
) -> Decimal:
    """Velocidad con la que el precio se acerca al umbral. Positiva: se acerca.
    Negativa: se aleja. Cero si ya está exactamente en el umbral (no hay hacia
    dónde converger) o si el precio no se mueve."""

    distance = threshold - current_price
    if distance == 0:
        return Decimal(0)
    direction = Decimal(1) if distance > 0 else Decimal(-1)
    return price_slope_per_second * direction


def compute_relative_liquidity(kalshi_depth: Decimal, binance_depth: Decimal) -> Decimal | None:
    """Relación entre la profundidad de Kalshi (un solo nivel, ver
    `docs/LIMITACIONES.md`) y la de Binance. No son unidades comparables de
    forma directa (contratos de Kalshi vs. BTC de Binance): es una relación
    relativa de escala, no una proporción con significado absoluto."""

    if binance_depth == 0:
        return None
    return kalshi_depth / binance_depth


def compute_model_market_disagreement(
    statistical_probability: Decimal, market_implied_probability: Decimal
) -> Decimal:
    """|probabilidad estadística base - probabilidad implícita del mercado de
    Kalshi|. Un desacuerdo grande no implica que el mercado esté equivocado —
    solo que vale la pena examinar la señal con más cuidado (fase 6)."""

    return abs(statistical_probability - market_implied_probability)


def compute_closeness_to_close(time_remaining_seconds: int, horizon_seconds: int) -> Decimal | None:
    """1 = recién abierto, 0 = a punto de cerrar. `None` si el horizonte total
    no se conoce o no es positivo."""

    if horizon_seconds <= 0:
        return None
    ratio = Decimal(time_remaining_seconds) / Decimal(horizon_seconds)
    return max(Decimal(0), min(Decimal(1), ratio))
