"""Diccionario central de textos visibles en español (sección 34 del megaprompt).

Ningún texto visible al usuario debe construirse fuera de este módulo (o de
`ExplanationService`, que reutiliza estas mismas tablas). Esto permite una única
prueba de idioma automatizada (`scripts/verificar_interfaz_espanol.py`) que
recorre el diccionario y las respuestas reales de la API.
"""

from __future__ import annotations

from app.domain.enums import (
    DataQualityLevel,
    FavoredSide,
    MarketStatus,
    OperationalOutcome,
    RiskLevel,
)

OUTCOME_TEXT: dict[OperationalOutcome, str] = {
    OperationalOutcome.UP: "SUBE",
    OperationalOutcome.DOWN: "BAJA",
    OperationalOutcome.NO_TRADE: "NO OPERAR",
    OperationalOutcome.MISSING_DATA: "FALTAN DATOS",
    OperationalOutcome.INCOMPATIBLE_MARKET: "MERCADO NO COMPATIBLE",
    OperationalOutcome.VALIDATING: "VALIDACIÓN EN CURSO",
}

QUALITY_TEXT: dict[DataQualityLevel, str] = {
    DataQualityLevel.GOOD: "BUENA",
    DataQualityLevel.ACCEPTABLE: "ACEPTABLE",
    DataQualityLevel.INSUFFICIENT: "INSUFICIENTE",
}

RISK_TEXT: dict[RiskLevel, str] = {
    RiskLevel.LOW: "BAJO",
    RiskLevel.MEDIUM: "MEDIO",
    RiskLevel.HIGH: "ALTO",
}

SIDE_TEXT: dict[FavoredSide, str] = {
    FavoredSide.YES: "SÍ",
    FavoredSide.NO: "NO",
}

MARKET_STATUS_TEXT: dict[MarketStatus, str] = {
    MarketStatus.OPEN: "ABIERTO",
    MarketStatus.CLOSED: "CERRADO",
    MarketStatus.RESOLVED: "RESUELTO",
}

DISCLAIMER = (
    "Esta herramienta ofrece análisis probabilístico. "
    "No garantiza resultados y no ejecuta operaciones."
)

MESSAGES = {
    "loading_market_data": "Cargando datos reales del mercado…",
    "updating_orderbook": "Actualizando el libro de órdenes…",
    "no_decision_yet": "Todavía no hay una decisión disponible.",
    "kalshi_unreachable": "No se pudo conectar con Kalshi.",
    "binance_unreachable": "No se pudo conectar con Binance.",
    "stale_data": "La información está atrasada. No se mostrará una señal.",
    "market_closed": "Este mercado ya cerró.",
    "no_compatible_markets": "No hay mercados compatibles disponibles en este momento.",
    "no_compatible_markets_explainer": (
        "KalshiGuard solo analiza mercados cuyas reglas pueden relacionarse de forma "
        "clara con la dirección de Bitcoin."
    ),
    "model_validating": "El modelo continúa en validación.",
}


def outcome_text(outcome: OperationalOutcome) -> str:
    return OUTCOME_TEXT[outcome]


def quality_text(level: DataQualityLevel) -> str:
    return QUALITY_TEXT[level]


def risk_text(level: RiskLevel) -> str:
    return RISK_TEXT[level]


def side_text(side: FavoredSide | None) -> str | None:
    return SIDE_TEXT[side] if side is not None else None


def market_status_text(status: MarketStatus) -> str:
    return MARKET_STATUS_TEXT[status]
