"""Une las fases 2-6 en un único ciclo de decisión por mercado: reconstruye el
`NormalizedMarket` desde la fila persistida, reúne los datos recientes de
Binance y Kalshi, calcula variables (fase 5), calidad (fase 4), probabilidad,
probabilidad de mercado, riesgo y la decisión final (fase 6), y persiste un
`DecisionRecord` inmutable.

Es la única pieza que sabe cómo encajar todos los servicios entre sí; nada
más en el sistema debería reconstruir un `NormalizedMarket` desde cero a
partir de una fila de `Market`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.binance_orderbook import OrderBookSyncState
from app.config import Settings
from app.domain.direction_translation import compute_favorable_directions
from app.domain.entities import NormalizedMarket
from app.domain.enums import DriftSeverity, OperationalOutcome
from app.features.feature_vector_builder import FeatureVectorInputs, build_feature_vector
from app.features.kalshi_features import compute_time_remaining_seconds
from app.features.price_series import candles_to_price_points, ticks_to_price_points
from app.models.decision_record import DecisionRecord
from app.models.market import Market
from app.repositories.binance_repository import BinanceRepository
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_snapshot_repository import MarketSnapshotRepository
from app.services.data_quality_service import DataQualityService, QualityAssessmentInput
from app.services.decision_engine import DecisionEngine, DecisionInput
from app.services.initial_engine import InitialEngineModel, is_motor_inicial
from app.services.market_probability_service import MarketProbabilityService
from app.services.probability_service import ChampionModelPort, ProbabilityService
from app.services.risk_assessment_service import RiskAssessmentService, RiskFactors

DEFAULT_SYMBOL = "BTCUSDT"


def normalized_market_from_row(market: Market) -> NormalizedMarket:
    """Reconstruye un `NormalizedMarket` a partir de una fila persistida de
    `Market`. `favorable_direction_yes/no` no se guardan como columnas propias
    porque son una función pura de `event_type`/`comparator`
    (`compute_favorable_directions`) — recalcularlas evita que puedan
    desincronizarse de los campos de los que dependen."""

    partial = NormalizedMarket(
        asset=market.asset,
        event_type=market.event_type,
        comparator=market.comparator,
        threshold=market.threshold,
        threshold_high=market.threshold_high,
        window_start=market.open_time,
        window_end=market.close_time,
        resolution_source=market.resolution_source,
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=(
            int((market.close_time - market.open_time).total_seconds())
            if market.open_time and market.close_time
            else None
        ),
        compatibility=market.compatibility,
        incompatibility_reason=market.incompatibility_reason,
        interpretation_confidence=market.interpretation_confidence,
    )
    favorable_yes, favorable_no = compute_favorable_directions(partial)
    return replace(
        partial, favorable_direction_yes=favorable_yes, favorable_direction_no=favorable_no
    )


def _decimal_or_none(value: object) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


# Sección 6: "si era operable" — una decisión es operable si y solo si el
# motor llegó a emitir SUBE o BAJA. Todas las demás condiciones que
# `DecisionEngine` ya exige antes de llegar ahí (calidad suficiente, mercado
# abierto y compatible, riesgo e incertidumbre aceptables, ventaja
# suficiente) son prerrequisitos de esa misma rama — nunca se recalculan por
# separado aquí, para no duplicar ni desincronizar la lógica de negocio.
_OPERABLE_OUTCOMES = frozenset({OperationalOutcome.UP, OperationalOutcome.DOWN})


def _origin_for(model_version: str | None) -> str:
    """"MOTOR_INICIAL" o "MODELO_CAMPEON" (sección 5: "cada decisión debe
    guardar un campo que indique su origen"). Nunca `None`: incluso sin
    ninguna probabilidad disponible (`model_version=None`, ej. mercado
    incompatible o cerrado) se documenta como motor inicial, porque es el
    único motor que este sistema opera por defecto."""

    if model_version and not is_motor_inicial(model_version):
        return "MODELO_CAMPEON"
    return "MOTOR_INICIAL"


@dataclass(frozen=True)
class DecisionCycleResult:
    record: DecisionRecord
    normalized_market: NormalizedMarket
    time_remaining_seconds: int | None


class DecisionOrchestrator:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        model: ChampionModelPort | None = None,
        symbol: str = DEFAULT_SYMBOL,
        drift_severity: DriftSeverity = DriftSeverity.NONE,
    ) -> None:
        self._session = session
        self._settings = settings
        self._symbol = symbol
        self._drift_severity = drift_severity
        self._market_snapshot_repo = MarketSnapshotRepository(session)
        self._binance_repo = BinanceRepository(session)
        self._decision_repo = DecisionRecordRepository(session)
        self._data_quality_service = DataQualityService(settings)
        # Motor operativo inicial (sección "arquitectura obligatoria"): si no
        # se pasa un modelo campeón explícito, el sistema sigue produciendo
        # decisiones reales con el motor determinista en vez de declararse
        # sin predicción disponible. `load_champion_model` ya envuelve el
        # campeón real (si existe) en el mismo mecanismo de reserva
        # (`CascadingModel`) — este `InitialEngineModel` es solo el
        # respaldo para cuando ni siquiera se intentó cargar un campeón.
        self._probability_service = ProbabilityService(model or InitialEngineModel(settings))
        self._market_probability_service = MarketProbabilityService(settings)
        self._risk_service = RiskAssessmentService(settings)
        self._decision_engine = DecisionEngine(settings)

    async def run_for_market(
        self, market: Market, as_of: datetime | None = None
    ) -> DecisionCycleResult:
        as_of = as_of or datetime.now(UTC)
        normalized = normalized_market_from_row(market)

        kalshi_snapshot = await self._market_snapshot_repo.latest_for_market(market.id)
        ticks = await self._binance_repo.list_recent_ticks(
            symbol=self._symbol, before=as_of, limit=500
        )
        candles = await self._binance_repo.list_recent_candles(
            provider="binance", symbol=self._symbol, interval="1m", before=as_of, limit=200
        )
        price_points = ticks_to_price_points(ticks) + candles_to_price_points(candles)

        time_remaining = compute_time_remaining_seconds(normalized.window_end, as_of)

        feature_vector = build_feature_vector(
            market.id,
            FeatureVectorInputs(
                as_of=as_of,
                market=normalized,
                binance_price_points=price_points,
                kalshi_snapshot=kalshi_snapshot,
            ),
        )

        quality = self._data_quality_service.assess(
            QualityAssessmentInput(
                now=as_of,
                # Se usa `received_timestamp` (cuándo lo obtuvimos) y no
                # `provider_timestamp` (el `updated_time` de Kalshi, que solo
                # cambia cuando el precio del mercado se mueve). Un mercado
                # ilíquido que no reprecia en 30s es una observación válida y
                # reciente, no una desconexión; usar `provider_timestamp` aquí
                # marcaba como INSUFICIENTE casi cualquier mercado sano.
                kalshi_timestamp=kalshi_snapshot.received_timestamp if kalshi_snapshot else None,
                kalshi_yes_bid=kalshi_snapshot.yes_bid if kalshi_snapshot else None,
                kalshi_yes_ask=kalshi_snapshot.yes_ask if kalshi_snapshot else None,
                kalshi_depth=(
                    kalshi_snapshot.yes_bid_size + kalshi_snapshot.yes_ask_size
                    if kalshi_snapshot
                    else None
                ),
                binance_timestamp=ticks[0].received_timestamp if ticks else None,
                binance_bid=ticks[0].bid if ticks else None,
                binance_ask=ticks[0].ask if ticks else None,
                binance_orderbook_state=OrderBookSyncState.SYNCHRONIZED if ticks else None,
            )
        )

        probability = self._probability_service.assess(feature_vector.values)
        market_probability = self._market_probability_service.assess(kalshi_snapshot)

        risk = self._risk_service.assess(
            RiskFactors(
                compatibility=normalized.compatibility,
                data_quality=quality.level,
                time_remaining_seconds=time_remaining,
                volatility_regime=_decimal_or_none(
                    feature_vector.values.get("btc_volatility_regime")
                ),
                uncertainty=probability.uncertainty,
                model_market_disagreement=_decimal_or_none(
                    feature_vector.values.get("model_market_disagreement")
                ),
                drift_severity=self._drift_severity,
            )
        )

        decision = self._decision_engine.decide(
            DecisionInput(
                market=normalized,
                market_status=market.status,
                data_quality=quality.level,
                probability=probability,
                market_probability=market_probability,
                risk=risk,
                time_remaining_seconds=time_remaining,
            )
        )

        record = await self._decision_repo.create(
            market_id=market.id,
            timestamp_decision=as_of,
            outcome=decision.outcome,
            risk=decision.risk,
            data_quality=decision.quality,
            reasons=list(decision.reasons),
            direction=decision.direction,
            favored_side=decision.favored_side,
            probability_estimated=decision.probability_estimated,
            probability_market=decision.probability_market,
            edge_points=decision.edge_points,
            interval_lower=decision.interval_lower,
            interval_upper=decision.interval_upper,
            uncertainty=probability.uncertainty,
            model_version=decision.model_version,
            feature_version=feature_vector.feature_version,
            input_hash=feature_vector.content_hash,
            time_remaining_seconds=time_remaining,
            decision_origin=_origin_for(decision.model_version),
            operable=decision.outcome in _OPERABLE_OUTCOMES,
        )

        return DecisionCycleResult(
            record=record, normalized_market=normalized, time_remaining_seconds=time_remaining
        )
