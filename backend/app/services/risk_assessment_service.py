"""`RiskAssessmentService` (sección 28 de la especificación).

Produce un nivel cerrado (`BAJO`/`MEDIO`/`ALTO`), nunca una recomendación de
tamaño monetario (sección 28: "no calcules cuánto dinero apostar"). Por
defecto, riesgo `ALTO` implica `NO OPERAR` — esa regla la aplica
`DecisionEngine`, no este servicio.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from app.config import Settings
from app.domain.enums import DataQualityLevel, DriftSeverity, MarketCompatibility, RiskLevel

_HIGH_VOLATILITY_REGIME_RATIO = Decimal("2")
_HIGH_MODEL_MARKET_DISAGREEMENT = Decimal("0.15")


@dataclass(frozen=True)
class RiskFactors:
    compatibility: MarketCompatibility
    data_quality: DataQualityLevel
    time_remaining_seconds: int | None
    volatility_regime: Decimal | None = None
    uncertainty: Decimal | None = None
    model_market_disagreement: Decimal | None = None
    drift_severity: DriftSeverity = DriftSeverity.NONE


@dataclass(frozen=True)
class RiskAssessment:
    level: RiskLevel
    reasons: tuple[str, ...] = field(default_factory=tuple)


class RiskAssessmentService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def assess(self, factors: RiskFactors) -> RiskAssessment:
        if factors.compatibility != MarketCompatibility.COMPATIBLE:
            return RiskAssessment(RiskLevel.HIGH, ("INCOMPATIBLE_MARKET",))

        if factors.data_quality == DataQualityLevel.INSUFFICIENT:
            return RiskAssessment(RiskLevel.HIGH, ("INSUFFICIENT_DATA_QUALITY",))

        if factors.drift_severity == DriftSeverity.SEVERE:
            # Sección 25: "bloquea señales si el riesgo es alto" ante deriva
            # importante — reutiliza la regla ya existente de que un riesgo
            # ALTO siempre termina en NO OPERAR (DecisionEngine).
            return RiskAssessment(RiskLevel.HIGH, ("DRIFT_DETECTED",))

        if (
            factors.time_remaining_seconds is not None
            and factors.time_remaining_seconds < self._settings.min_seconds_to_close
        ):
            return RiskAssessment(RiskLevel.HIGH, ("TOO_CLOSE_TO_EXPIRATION",))

        if factors.uncertainty is not None and factors.uncertainty > Decimal(
            str(self._settings.max_allowed_uncertainty)
        ):
            return RiskAssessment(RiskLevel.HIGH, ("HIGH_UNCERTAINTY",))

        medium_reasons: list[str] = []

        if (
            factors.time_remaining_seconds is not None
            and factors.time_remaining_seconds > self._settings.max_seconds_to_close
        ):
            medium_reasons.append("HORIZON_TOO_FAR")

        if (
            factors.volatility_regime is not None
            and factors.volatility_regime > _HIGH_VOLATILITY_REGIME_RATIO
        ):
            medium_reasons.append("ELEVATED_VOLATILITY_REGIME")

        if factors.data_quality == DataQualityLevel.ACCEPTABLE:
            medium_reasons.append("ACCEPTABLE_QUALITY")

        if (
            factors.model_market_disagreement is not None
            and factors.model_market_disagreement > _HIGH_MODEL_MARKET_DISAGREEMENT
        ):
            medium_reasons.append("MODEL_MARKET_DISAGREEMENT")

        if factors.drift_severity == DriftSeverity.MINOR:
            medium_reasons.append("MINOR_DRIFT_DETECTED")

        if medium_reasons:
            return RiskAssessment(RiskLevel.MEDIUM, tuple(medium_reasons))
        return RiskAssessment(RiskLevel.LOW, ())
