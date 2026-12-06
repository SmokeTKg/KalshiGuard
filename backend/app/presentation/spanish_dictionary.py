"""Diccionario central de textos visibles en español (sección 34 de la especificación).

Ningún texto visible al usuario debe construirse fuera de este módulo (o de
`ExplanationService`, que reutiliza estas mismas tablas). Esto permite una única
prueba de idioma automatizada (`scripts/verificar_interfaz_espanol.py`) que
recorre el diccionario y las respuestas reales de la API.
"""

from __future__ import annotations

from app.domain.enums import (
    DataQualityLevel,
    DriftSeverity,
    FavoredSide,
    MarketStatus,
    OperationalOutcome,
    ResolutionStatus,
    RiskLevel,
)
from app.services.initial_engine import is_motor_inicial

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

OUTCOME_TITLE_TEXT: dict[OperationalOutcome, str] = {
    OperationalOutcome.UP: "Se espera una subida",
    OperationalOutcome.DOWN: "Se espera una bajada",
    OperationalOutcome.NO_TRADE: "No conviene operar",
    OperationalOutcome.MISSING_DATA: "Faltan datos",
    OperationalOutcome.INCOMPATIBLE_MARKET: "Mercado no compatible",
    OperationalOutcome.VALIDATING: "Validación en curso",
}

OUTCOME_SUMMARY_TEXT: dict[OperationalOutcome, str] = {
    OperationalOutcome.UP: "Los datos favorecen una subida de Bitcoin.",
    OperationalOutcome.DOWN: "Los datos favorecen una bajada de Bitcoin.",
    OperationalOutcome.NO_TRADE: "No existe una ventaja suficiente en este momento.",
    OperationalOutcome.MISSING_DATA: "La información está atrasada o es inconsistente.",
    OperationalOutcome.INCOMPATIBLE_MARKET: (
        "Las reglas de este mercado no permiten relacionarlas de forma clara con la "
        "dirección de Bitcoin."
    ),
    OperationalOutcome.VALIDATING: (
        "El modelo todavía no tiene suficiente evidencia histórica para aprobarse."
    ),
}

RISK_HELP_TEXT: dict[RiskLevel, str] = {
    RiskLevel.LOW: "Las condiciones actuales son relativamente estables.",
    RiskLevel.MEDIUM: "El movimiento puede cambiar con rapidez.",
    RiskLevel.HIGH: "Las condiciones actuales son demasiado inciertas para operar.",
}

QUALITY_HELP_TEXT: dict[DataQualityLevel, str] = {
    DataQualityLevel.GOOD: "Los datos están actualizados y ambas fuentes coinciden.",
    DataQualityLevel.ACCEPTABLE: "Los datos son utilizables, pero con alguna limitación menor.",
    DataQualityLevel.INSUFFICIENT: "Los datos no son suficientes para confiar en una señal.",
}

RESOLUTION_STATUS_TEXT: dict[ResolutionStatus, str] = {
    ResolutionStatus.PENDING: "PENDIENTE",
    ResolutionStatus.HIT: "ACERTADA",
    ResolutionStatus.MISS: "INCORRECTA",
    ResolutionStatus.ABSTENTION: "ABSTENCIÓN",
}

DRIFT_SEVERITY_TEXT: dict[DriftSeverity, str] = {
    DriftSeverity.NONE: "SIN CAMBIOS RELEVANTES",
    DriftSeverity.MINOR: "CAMBIO LEVE DETECTADO",
    DriftSeverity.SEVERE: "CAMBIO IMPORTANTE DETECTADO",
}

NO_MODEL_TEXT = "Sin modelo entrenado (validación en curso)"
MOTOR_INICIAL_TEXT = "Motor inicial (determinista)"

# Sección 5: "cada decisión debe guardar un campo que indique su origen" —
# distinto del estado de aprendizaje (`APRENDIZAJE_ESTADO_TEXT`), que
# describe el sistema en su conjunto en este momento, no una decisión
# concreta ya persistida.
DECISION_ORIGIN_TEXT: dict[str, str] = {
    "MOTOR_INICIAL": "Motor inicial",
    "MODELO_CAMPEON": "Modelo campeón",
}
DECISION_ORIGIN_SIN_DATO = "No disponible"

APRENDIZAJE_APROBADO_TEXT = "Modelo campeón aprobado"
APRENDIZAJE_VALIDACION_TEXT = "Validación en curso"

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


def outcome_title_text(outcome: OperationalOutcome) -> str:
    return OUTCOME_TITLE_TEXT[outcome]


def outcome_summary_text(outcome: OperationalOutcome) -> str:
    return OUTCOME_SUMMARY_TEXT[outcome]


def risk_help_text(level: RiskLevel) -> str:
    return RISK_HELP_TEXT[level]


def quality_help_text(level: DataQualityLevel) -> str:
    return QUALITY_HELP_TEXT[level]


def resolution_status_text(status: ResolutionStatus) -> str:
    return RESOLUTION_STATUS_TEXT[status]


def drift_severity_text(severity: DriftSeverity) -> str:
    return DRIFT_SEVERITY_TEXT[severity]


def model_version_text(model_version: str | None) -> str:
    if model_version is None:
        return NO_MODEL_TEXT
    if is_motor_inicial(model_version):
        return MOTOR_INICIAL_TEXT
    return model_version


def decision_origin_text(decision_origin: str | None) -> str:
    if decision_origin is None:
        return DECISION_ORIGIN_SIN_DATO
    return DECISION_ORIGIN_TEXT.get(decision_origin, DECISION_ORIGIN_SIN_DATO)


def learning_status_text(*, has_champion: bool) -> str:
    return APRENDIZAJE_APROBADO_TEXT if has_champion else APRENDIZAJE_VALIDACION_TEXT
