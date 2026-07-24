"""Diccionario de razones internas → texto en español (sección 54).

Cada código interno que `DecisionEngine`/`RiskAssessmentService` puede producir
tiene una traducción determinista aquí. No es generación libre: son plantillas
fijas, así que nunca pueden "inventar" un hecho que no esté respaldado por el
código que las produjo.
"""

from __future__ import annotations

REASON_TEXT: dict[str, str] = {
    "INCOMPATIBLE_MARKET": (
        "Las reglas de este mercado no permiten traducirlo de forma segura a SUBE o BAJA."
    ),
    "MARKET_CLOSED": "Este mercado ya cerró.",
    "INSUFFICIENT_DATA_QUALITY": "Los datos disponibles están atrasados o son inconsistentes.",
    "NO_CHAMPION_MODEL": "El modelo aún necesita más mercados resueltos.",
    "NO_PROBABILITY_ANCHOR": (
        "Faltan datos indispensables de este ciclo (precio, umbral, volatilidad o "
        "tiempo restante) para calcular una probabilidad."
    ),
    "HIGH_RISK": "El riesgo actual es demasiado alto para operar con confianza.",
    "TOO_CLOSE_TO_EXPIRATION": "Queda muy poco tiempo para una señal confiable.",
    "HORIZON_TOO_FAR": "Todavía falta mucho tiempo para el cierre de este mercado.",
    "ELEVATED_VOLATILITY_REGIME": "El movimiento reciente puede cambiar con rapidez.",
    "ACCEPTABLE_QUALITY": "La calidad de los datos es aceptable, pero no óptima.",
    "MODEL_MARKET_DISAGREEMENT": "Los modelos no coinciden lo suficiente.",
    "HIGH_UNCERTAINTY": "La incertidumbre de la estimación es demasiado alta.",
    "UNRELIABLE_MARKET_PRICE": "El mercado tiene poca liquidez.",
    "LOW_DEPTH": "El mercado tiene poca liquidez.",
    "WIDE_SPREAD": "El diferencial de precios de este mercado es demasiado amplio.",
    "INSUFFICIENT_EDGE": (
        "La diferencia entre la probabilidad estimada y la del mercado es demasiado pequeña."
    ),
    "UNTRANSLATABLE_DIRECTION": (
        "Las reglas de este mercado no permiten traducirlo de forma segura a SUBE o BAJA."
    ),
    "SUFFICIENT_EDGE_YES": (
        "La probabilidad estimada supera claramente la probabilidad actual del mercado."
    ),
    "SUFFICIENT_EDGE_NO": (
        "La probabilidad estimada supera claramente la probabilidad actual del mercado."
    ),
    "DRIFT_DETECTED": "Se detectó un cambio importante en el comportamiento reciente del sistema.",
    "MINOR_DRIFT_DETECTED": "Se detectó un cambio leve en el comportamiento reciente del sistema.",
}

MAX_REASONS_SHOWN = 3


def translate_reasons(reason_codes: tuple[str, ...] | list[str]) -> list[str]:
    """Traduce hasta `MAX_REASONS_SHOWN` códigos internos a texto en español,
    sin duplicados y preservando el orden en que el motor los produjo."""

    translated: list[str] = []
    for code in reason_codes:
        text = REASON_TEXT.get(code)
        if text is None or text in translated:
            continue
        translated.append(text)
        if len(translated) >= MAX_REASONS_SHOWN:
            break
    return translated
