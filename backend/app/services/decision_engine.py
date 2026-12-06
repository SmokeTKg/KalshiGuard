"""`DecisionEngine` determinista (sección 29 de la especificación).

Sigue el orden de la "Pseudológica" de la sección 29 (mercado incompatible →
faltan datos → sin modelo → riesgo alto → incertidumbre → ventaja →
traducción dirección/lado), con dos pasos adicionales razonables que la lista
numerada de la misma sección sí menciona pero la pseudológica resumida omite:
mercado cerrado (numeral 6) y confiabilidad del precio de mercado (numerales
8-9, ya resumidos en `MarketProbabilityAssessment.reliable` por la fase 5/6).

Varias comprobaciones de grano fino (profundidad, diferencial, tiempo
demasiado corto, incertidumbre) ya están resumidas en `RiskLevel` (sección 28)
y `DataQualityLevel` (sección 15) antes de llegar aquí — evita reimplementar
la misma lógica dos veces.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.config import Settings
from app.domain.entities import NormalizedMarket
from app.domain.enums import (
    DataQualityLevel,
    FavoredSide,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
    PriceDirection,
    RiskLevel,
)
from app.services.market_probability_service import MarketProbabilityAssessment, compute_edge
from app.services.probability_service import ProbabilityAssessment
from app.services.risk_assessment_service import RiskAssessment


@dataclass(frozen=True)
class DecisionInput:
    market: NormalizedMarket
    market_status: MarketStatus
    data_quality: DataQualityLevel
    probability: ProbabilityAssessment
    market_probability: MarketProbabilityAssessment
    risk: RiskAssessment
    time_remaining_seconds: int | None


@dataclass(frozen=True)
class Decision:
    outcome: OperationalOutcome
    quality: DataQualityLevel
    risk: RiskLevel
    reasons: tuple[str, ...]
    direction: PriceDirection | None = None
    favored_side: FavoredSide | None = None
    probability_estimated: Decimal | None = None
    probability_market: Decimal | None = None
    interval_lower: Decimal | None = None
    interval_upper: Decimal | None = None
    edge_points: Decimal | None = None
    model_version: str | None = None


class DecisionEngine:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def decide(self, data: DecisionInput) -> Decision:
        quality = data.data_quality
        risk = data.risk.level
        market_probability = data.market_probability.probability_yes
        model_version = data.probability.model_version

        if data.market.compatibility != MarketCompatibility.COMPATIBLE:
            return Decision(
                OperationalOutcome.INCOMPATIBLE_MARKET,
                quality,
                risk,
                ("INCOMPATIBLE_MARKET",),
                probability_market=market_probability,
                model_version=model_version,
            )

        if data.market_status != MarketStatus.OPEN:
            return Decision(
                OperationalOutcome.NO_TRADE,
                quality,
                risk,
                ("MARKET_CLOSED",),
                probability_market=market_probability,
                model_version=model_version,
            )

        if data.data_quality == DataQualityLevel.INSUFFICIENT:
            return Decision(
                OperationalOutcome.MISSING_DATA,
                quality,
                risk,
                ("INSUFFICIENT_DATA_QUALITY",),
                probability_market=market_probability,
                model_version=model_version,
            )

        if not data.probability.available:
            # Ni el modelo campeón ni el motor inicial determinista pudieron
            # producir una probabilidad para este ciclo (falta el precio, el
            # umbral, la volatilidad observada, o el mercado usa un
            # comparador que el ancla estadística no soporta) — esto es
            # genuinamente "falta un dato indispensable para interpretar el
            # ciclo actual" (sección 10), nunca "todavía no hay historial o
            # modelo entrenado": la ausencia de un modelo campeón por sí sola
            # NUNCA llega a esta rama, porque `CascadingModel` siempre cae al
            # motor inicial antes de reportar `available=False`.
            return Decision(
                OperationalOutcome.MISSING_DATA,
                quality,
                risk,
                ("NO_PROBABILITY_ANCHOR",),
                probability_market=market_probability,
                model_version=model_version,
            )

        probability_estimated = data.probability.probability_yes
        interval_lower = data.probability.interval_lower
        interval_upper = data.probability.interval_upper

        if risk == RiskLevel.HIGH:
            return Decision(
                OperationalOutcome.NO_TRADE,
                quality,
                risk,
                ("HIGH_RISK", *data.risk.reasons),
                probability_estimated=probability_estimated,
                probability_market=market_probability,
                interval_lower=interval_lower,
                interval_upper=interval_upper,
                model_version=model_version,
            )

        max_uncertainty = Decimal(str(self._settings.max_allowed_uncertainty))
        if (
            data.probability.uncertainty is not None
            and data.probability.uncertainty > max_uncertainty
        ):
            return Decision(
                OperationalOutcome.NO_TRADE,
                quality,
                risk,
                ("HIGH_UNCERTAINTY",),
                probability_estimated=probability_estimated,
                probability_market=market_probability,
                interval_lower=interval_lower,
                interval_upper=interval_upper,
                model_version=model_version,
            )

        if not data.market_probability.reliable:
            return Decision(
                OperationalOutcome.NO_TRADE,
                quality,
                risk,
                ("UNRELIABLE_MARKET_PRICE", *data.market_probability.warnings),
                probability_estimated=probability_estimated,
                probability_market=market_probability,
                interval_lower=interval_lower,
                interval_upper=interval_upper,
                model_version=model_version,
            )

        assert data.probability.probability_yes is not None
        assert data.probability.probability_no is not None
        assert data.market_probability.effective_cost_yes is not None
        assert data.market_probability.effective_cost_no is not None

        uncertainty_margin = data.probability.uncertainty or Decimal(0)
        edge_yes = compute_edge(
            data.probability.probability_yes,
            data.market_probability.effective_cost_yes,
            uncertainty_margin,
        )
        edge_no = compute_edge(
            data.probability.probability_no,
            data.market_probability.effective_cost_no,
            uncertainty_margin,
        )
        min_edge = Decimal(str(self._settings.min_edge_points)) / 100

        winning_side: FavoredSide | None = None
        winning_edge = max(edge_yes, edge_no)
        if edge_yes >= min_edge and edge_yes >= edge_no:
            winning_side = FavoredSide.YES
        elif edge_no >= min_edge and edge_no > edge_yes:
            winning_side = FavoredSide.NO

        if winning_side is None:
            return Decision(
                OperationalOutcome.NO_TRADE,
                quality,
                risk,
                ("INSUFFICIENT_EDGE",),
                probability_estimated=probability_estimated,
                probability_market=market_probability,
                interval_lower=interval_lower,
                interval_upper=interval_upper,
                edge_points=winning_edge * 100,
                model_version=model_version,
            )

        direction = (
            data.market.favorable_direction_yes
            if winning_side == FavoredSide.YES
            else data.market.favorable_direction_no
        )
        if direction is None:
            return Decision(
                OperationalOutcome.NO_TRADE,
                quality,
                risk,
                ("UNTRANSLATABLE_DIRECTION",),
                probability_estimated=probability_estimated,
                probability_market=market_probability,
                interval_lower=interval_lower,
                interval_upper=interval_upper,
                edge_points=winning_edge * 100,
                model_version=model_version,
            )

        outcome = (
            OperationalOutcome.UP if direction == PriceDirection.UP else OperationalOutcome.DOWN
        )
        return Decision(
            outcome,
            quality,
            risk,
            (f"SUFFICIENT_EDGE_{winning_side.value}",),
            direction=direction,
            favored_side=winning_side,
            probability_estimated=probability_estimated,
            probability_market=market_probability,
            interval_lower=interval_lower,
            interval_upper=interval_upper,
            edge_points=winning_edge * 100,
            model_version=model_version,
        )
