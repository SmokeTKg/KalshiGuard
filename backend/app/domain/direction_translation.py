"""Traducción entre la dirección esperada de Bitcoin y el lado favorecido de un
mercado de Kalshi (sección 8 del megaprompt).

Esta traducción se deriva exclusivamente de la representación semántica
normalizada (`NormalizedMarket`), nunca de palabras sueltas del título. Para
tipos de evento que dependen de la trayectoria del precio (tocar un nivel,
fallar en tocarlo, terminar dentro de un rango) no existe una traducción
simple y confiable, así que se devuelve `None` explícitamente en vez de
adivinar.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, FavoredSide, PriceDirection

# Tipos de evento para los que una dirección final de Bitcoin se traduce de forma
# fiable a un lado del mercado mediante una simple comparación al cierre.
_DIRECTLY_TRANSLATABLE_EVENT_TYPES = frozenset(
    {
        EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE,
        EventType.DAILY_OR_INTRADAY_CLOSE,
        EventType.PERCENTAGE_CHANGE,
    }
)


@dataclass(frozen=True)
class DirectionTranslation:
    favored_side: FavoredSide | None
    explanation: str


def _explanation_for(direction: PriceDirection, side: FavoredSide | None) -> str:
    if side is None:
        return (
            "Este mercado depende de la trayectoria del precio, no solo de su valor final, "
            "así que no existe una traducción simple y confiable entre dirección y lado."
        )
    if side == FavoredSide.YES:
        return (
            "Una subida de Bitcoin aumenta la probabilidad de que este mercado resuelva SÍ."
            if direction == PriceDirection.UP
            else "Una bajada de Bitcoin aumenta la probabilidad de que este mercado resuelva SÍ."
        )
    return (
        "Una subida de Bitcoin reduce la probabilidad de que este mercado resuelva SÍ."
        if direction == PriceDirection.UP
        else "Una bajada de Bitcoin reduce la probabilidad de que este mercado resuelva SÍ."
    )


def translate_direction_to_side(
    direction: PriceDirection, market: NormalizedMarket
) -> DirectionTranslation:
    """Traduce una dirección esperada de Bitcoin al lado favorecido de `market`.

    Devuelve `favored_side=None` cuando la traducción no puede hacerse de forma
    confiable (mercados de rango, de toque de nivel, o no compatibles). El
    llamador (DecisionEngine, fase 6) debe tratar `None` como NO_OPERAR o
    MERCADO_NO_COMPATIBLE según corresponda, nunca como un valor por defecto.
    """

    if market.event_type not in _DIRECTLY_TRANSLATABLE_EVENT_TYPES or market.comparator is None:
        side = None
    elif market.comparator == Comparator.GREATER_THAN:
        side = FavoredSide.YES if direction == PriceDirection.UP else FavoredSide.NO
    elif market.comparator == Comparator.LESS_THAN:
        side = FavoredSide.NO if direction == PriceDirection.UP else FavoredSide.YES
    else:
        # Comparator.BETWEEN (rango): una dirección aislada es insuficiente (sección 8).
        side = None

    return DirectionTranslation(
        favored_side=side,
        explanation=_explanation_for(direction, side),
    )
