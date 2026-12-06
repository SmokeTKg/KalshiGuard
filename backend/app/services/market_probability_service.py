"""`MarketProbabilityService` (sección 27 de la especificación).

Estima la probabilidad implícita de un mercado de Kalshi y el coste efectivo
de entrar en cada lado, a partir de la única información pública disponible
(mejor compra/venta de un solo nivel — ver `docs/LIMITACIONES.md`). Cuando la
profundidad es insuficiente o el diferencial es demasiado amplio, marca la
estimación como no confiable en vez de presentarla con una precisión que los
datos no respaldan.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.config import Settings
from app.models.market_snapshot import MarketSnapshot


@dataclass(frozen=True)
class MarketProbabilityAssessment:
    available: bool
    probability_yes: Decimal | None
    probability_no: Decimal | None
    effective_cost_yes: Decimal | None
    effective_cost_no: Decimal | None
    reliable: bool
    warnings: tuple[str, ...]


def compute_edge(
    model_probability: Decimal, effective_cost: Decimal, uncertainty_margin: Decimal
) -> Decimal:
    """sección 27: ventaja = probabilidad_modelo - coste_efectivo - margen_incertidumbre."""

    return model_probability - effective_cost - uncertainty_margin


class MarketProbabilityService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def assess(self, snapshot: MarketSnapshot | None) -> MarketProbabilityAssessment:
        if snapshot is None:
            return MarketProbabilityAssessment(
                available=False,
                probability_yes=None,
                probability_no=None,
                effective_cost_yes=None,
                effective_cost_no=None,
                reliable=False,
                warnings=("NO_KALSHI_DATA",),
            )

        yes_mid = (snapshot.yes_bid + snapshot.yes_ask) / 2
        no_mid = (snapshot.no_bid + snapshot.no_ask) / 2
        spread = snapshot.yes_ask - snapshot.yes_bid
        depth = snapshot.yes_bid_size + snapshot.yes_ask_size

        warnings: list[str] = []
        reliable = True
        if depth < self._settings.min_market_depth:
            warnings.append("LOW_DEPTH")
            reliable = False
        if spread > Decimal(str(self._settings.max_market_spread)):
            warnings.append("WIDE_SPREAD")
            reliable = False

        return MarketProbabilityAssessment(
            available=True,
            probability_yes=yes_mid,
            probability_no=no_mid,
            # Conservador: el coste de entrar es el precio de compra (ask) de
            # cada lado, no el punto medio — asume la peor ejecución razonable.
            effective_cost_yes=snapshot.yes_ask,
            effective_cost_no=snapshot.no_ask,
            reliable=reliable,
            warnings=tuple(warnings),
        )
