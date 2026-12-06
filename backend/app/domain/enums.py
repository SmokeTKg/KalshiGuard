"""Enumeraciones internas del dominio (código en inglés, nunca visible al usuario).

La traducción a español vive exclusivamente en `app.presentation.spanish_dictionary`
(sección 34 de la especificación). Ningún miembro de estos enums debe filtrarse a una
respuesta de la API pública sin pasar por el diccionario.
"""

from __future__ import annotations

import enum


class OperationalOutcome(enum.StrEnum):
    """El conjunto cerrado de conclusiones operativas (sección 6)."""

    UP = "UP"
    DOWN = "DOWN"
    NO_TRADE = "NO_TRADE"
    MISSING_DATA = "MISSING_DATA"
    INCOMPATIBLE_MARKET = "INCOMPATIBLE_MARKET"
    VALIDATING = "VALIDATING"


class FavoredSide(enum.StrEnum):
    YES = "YES"
    NO = "NO"


class PriceDirection(enum.StrEnum):
    """Dirección esperada de Bitcoin, independiente del lado de un mercado (sección 8)."""

    UP = "UP"
    DOWN = "DOWN"


class DataQualityLevel(enum.StrEnum):
    GOOD = "GOOD"
    ACCEPTABLE = "ACCEPTABLE"
    INSUFFICIENT = "INSUFFICIENT"


class RiskLevel(enum.StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class MarketStatus(enum.StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    RESOLVED = "RESOLVED"


class MarketCompatibility(enum.StrEnum):
    """Resultado de MarketDirectionInterpreter (sección 7)."""

    COMPATIBLE = "COMPATIBLE"
    INCOMPATIBLE = "INCOMPATIBLE"
    UNDER_REVIEW = "UNDER_REVIEW"


class Comparator(enum.StrEnum):
    """Operador de comparación entre el precio y el umbral del mercado (sección 7)."""

    GREATER_THAN = "GREATER_THAN"
    LESS_THAN = "LESS_THAN"
    BETWEEN = "BETWEEN"


class EventType(enum.StrEnum):
    """Tipos de evento que MarketDirectionInterpreter puede reconocer (sección 7)."""

    PRICE_ABOVE_THRESHOLD_AT_CLOSE = "PRICE_ABOVE_THRESHOLD_AT_CLOSE"
    PRICE_BELOW_THRESHOLD_AT_CLOSE = "PRICE_BELOW_THRESHOLD_AT_CLOSE"
    PRICE_WITHIN_RANGE = "PRICE_WITHIN_RANGE"
    TOUCH_LEVEL_BEFORE_DATE = "TOUCH_LEVEL_BEFORE_DATE"
    FAIL_TO_TOUCH_LEVEL = "FAIL_TO_TOUCH_LEVEL"
    DAILY_OR_INTRADAY_CLOSE = "DAILY_OR_INTRADAY_CLOSE"
    PERCENTAGE_CHANGE = "PERCENTAGE_CHANGE"
    NON_DIRECTIONAL = "NON_DIRECTIONAL"
    UNKNOWN_FORMAT = "UNKNOWN_FORMAT"


class DataQualityEventType(enum.StrEnum):
    """Tipos de incidente que `DataQualityService` puede detectar (sección 15)."""

    STALE_DATA = "STALE_DATA"
    SEQUENCE_GAP = "SEQUENCE_GAP"
    CROSSED_BOOK = "CROSSED_BOOK"
    INSUFFICIENT_DEPTH = "INSUFFICIENT_DEPTH"
    WIDE_SPREAD = "WIDE_SPREAD"
    TEMPORAL_MISALIGNMENT = "TEMPORAL_MISALIGNMENT"


class ResolutionStatus(enum.StrEnum):
    """Estado de un `DecisionRecord` frente al resultado oficial (sección 38).

    `ABSTENTION` es un tercer resultado, no un caso especial de `MISS`: cubre
    cualquier decisión que nunca afirmó una dirección (`NO_TRADE`,
    `MISSING_DATA`, `INCOMPATIBLE_MARKET`, `VALIDATING`), así que no puede
    haber "acertado" ni "fallado" frente al resultado oficial.
    """

    PENDING = "PENDING"
    HIT = "HIT"
    MISS = "MISS"
    ABSTENTION = "ABSTENTION"


class DriftSeverity(enum.StrEnum):
    """Severidad de una señal de deriva (sección 25). `SEVERE` bloquea
    señales operativas (vía `RiskAssessmentService` → riesgo `ALTO`) y
    prohíbe promover un modelo nuevo mientras persista."""

    NONE = "NONE"
    MINOR = "MINOR"
    SEVERE = "SEVERE"


class ModelStatus(enum.StrEnum):
    """Estados del registro de modelos (sección 24)."""

    CANDIDATE = "CANDIDATE"
    IN_VALIDATION = "IN_VALIDATION"
    APPROVED = "APPROVED"
    CHAMPION = "CHAMPION"
    RETIRED = "RETIRED"
    REJECTED = "REJECTED"
