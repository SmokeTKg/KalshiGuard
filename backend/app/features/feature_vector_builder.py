"""Orquesta todas las variables (secciones 16-19) en un único vector versionado
(sección 14.8). Es la única puerta de entrada que el resto del sistema
(motor de decisión, entrenamiento) debería usar para obtener variables — nunca
debe llamar a los módulos de `app/features/*` por separado, para que la
versión (`FEATURE_VECTOR_VERSION`) siempre describa el conjunto completo.

Todas las entradas ya deben venir acotadas a `as_of` (los repositorios de la
fase 4 filtran con `before=as_of`); `build_feature_vector` es una función pura
sobre datos ya cargados, así que es trivial de probar sin base de datos.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator
from app.features.bitcoin_price_features import (
    compute_all_standard_returns,
    compute_distance_from_moving_average,
    compute_range_position,
    compute_realized_volatility,
    compute_recent_slope,
    compute_volatility_regime_ratio,
)
from app.features.cross_features import (
    compute_base_exceedance_probability,
    compute_between_probability,
    compute_closeness_to_close,
    compute_convergence_velocity,
    compute_model_market_disagreement,
    compute_relative_liquidity,
    compute_threshold_distance,
)
from app.features.kalshi_features import (
    compute_distance_to_extremes,
    compute_single_level_depth,
    compute_time_remaining_seconds,
    compute_yes_no_consistency_gap,
    snapshots_to_price_points,
    yes_mid_price,
)
from app.features.kalshi_features import (
    compute_spread as compute_kalshi_spread,
)
from app.features.orderbook_features import (
    OrderBookState,
    compute_depth,
    compute_imbalance,
    compute_microprice_distance_bps,
    compute_spread_bps,
)
from app.features.price_series import PricePoint
from app.features.wall_pressure_baseline import (
    compute_wall_persistence,
    compute_wall_pressure_score,
)
from app.models.market_snapshot import MarketSnapshot

FEATURE_VECTOR_VERSION = "v1"

_VOLATILITY_WINDOW_SECONDS = 3600
_SHORT_VOLATILITY_WINDOW_SECONDS = 300
_MOVING_AVERAGE_WINDOW_SECONDS = 900
_RANGE_WINDOW_SECONDS = 3600
_SLOPE_WINDOW_SECONDS = 300
_KALSHI_RETURN_WINDOW_SECONDS = 300
_KALSHI_VOLATILITY_WINDOW_SECONDS = 900


@dataclass(frozen=True)
class FeatureVectorInputs:
    as_of: datetime
    market: NormalizedMarket
    binance_price_points: list[PricePoint] = field(default_factory=list)
    binance_order_book: OrderBookState | None = None
    binance_order_book_history: list[OrderBookState] = field(default_factory=list)
    kalshi_snapshot: MarketSnapshot | None = None
    kalshi_snapshot_history: list[MarketSnapshot] = field(default_factory=list)


@dataclass(frozen=True)
class FeatureVector:
    market_id: int
    timestamp_decision: datetime
    feature_version: str
    values: dict[str, Any]
    content_hash: str


def _last_price_at_or_before(points: list[PricePoint], as_of: datetime) -> PricePoint | None:
    candidates = [p for p in points if p.timestamp <= as_of]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.timestamp)


def _serialize(values: dict[str, Any]) -> dict[str, Any]:
    serialized: dict[str, Any] = {}
    for key, value in values.items():
        if isinstance(value, Decimal):
            serialized[key] = str(value)
        elif hasattr(value, "value"):  # enums
            serialized[key] = value.value
        else:
            serialized[key] = value
    return serialized


def _content_hash(serialized: dict[str, Any]) -> str:
    canonical = json.dumps(serialized, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_feature_vector(market_id: int, inputs: FeatureVectorInputs) -> FeatureVector:
    values: dict[str, Any] = {}
    as_of = inputs.as_of
    points = inputs.binance_price_points

    # --- Bitcoin: precio, retorno, volatilidad (sección 16.1, 16.2) ---
    for label, return_value in compute_all_standard_returns(points, as_of).items():
        values[f"btc_return_{label}"] = return_value

    volatility_1h = compute_realized_volatility(points, as_of, _VOLATILITY_WINDOW_SECONDS)
    values["btc_volatility_1h"] = volatility_1h
    values["btc_volatility_5m"] = compute_realized_volatility(
        points, as_of, _SHORT_VOLATILITY_WINDOW_SECONDS
    )
    values["btc_volatility_regime"] = compute_volatility_regime_ratio(
        points, as_of, _SHORT_VOLATILITY_WINDOW_SECONDS, _VOLATILITY_WINDOW_SECONDS
    )
    values["btc_moving_average_distance_15m"] = compute_distance_from_moving_average(
        points, as_of, _MOVING_AVERAGE_WINDOW_SECONDS
    )
    range_position = compute_range_position(points, as_of, _RANGE_WINDOW_SECONDS)
    values["btc_range_position_1h"] = range_position.position if range_position else None
    recent_slope = compute_recent_slope(points, as_of, _SLOPE_WINDOW_SECONDS)
    values["btc_recent_slope_5m"] = recent_slope

    current_price_point = _last_price_at_or_before(points, as_of)

    # --- Binance: libro de órdenes (sección 16.3) ---
    book = inputs.binance_order_book
    if book is not None:
        values["binance_spread_bps"] = compute_spread_bps(book)
        values["binance_imbalance"] = compute_imbalance(book)
        values["binance_microprice_distance_bps"] = compute_microprice_distance_bps(book)
        values["binance_bid_depth"] = compute_depth(book.bids)
        values["binance_ask_depth"] = compute_depth(book.asks)
        values["wall_pressure_score"] = compute_wall_pressure_score(book)

    if inputs.binance_order_book_history:
        values["wall_persistence_bid"] = compute_wall_persistence(
            inputs.binance_order_book_history, "BID"
        )
        values["wall_persistence_ask"] = compute_wall_persistence(
            inputs.binance_order_book_history, "ASK"
        )

    # --- Kalshi (sección 18) ---
    kalshi_time_remaining = compute_time_remaining_seconds(inputs.market.window_end, as_of)
    values["kalshi_time_remaining_seconds"] = kalshi_time_remaining

    kalshi_snapshot = inputs.kalshi_snapshot
    if kalshi_snapshot is not None:
        values["kalshi_yes_mid"] = yes_mid_price(kalshi_snapshot)
        values["kalshi_spread"] = compute_kalshi_spread(kalshi_snapshot)
        values["kalshi_depth"] = compute_single_level_depth(kalshi_snapshot)
        values["kalshi_consistency_gap"] = compute_yes_no_consistency_gap(kalshi_snapshot)
        values["kalshi_distance_to_extremes"] = compute_distance_to_extremes(kalshi_snapshot)

    if inputs.kalshi_snapshot_history:
        kalshi_points = snapshots_to_price_points(inputs.kalshi_snapshot_history)
        values["kalshi_return_5m"] = compute_realized_volatility(
            kalshi_points, as_of, _KALSHI_RETURN_WINDOW_SECONDS
        )
        values["kalshi_volatility_15m"] = compute_realized_volatility(
            kalshi_points, as_of, _KALSHI_VOLATILITY_WINDOW_SECONDS
        )

    # --- Cruzadas (sección 19) ---
    if current_price_point is not None and inputs.market.threshold is not None:
        threshold_distance = compute_threshold_distance(
            current_price_point.price, inputs.market.threshold, volatility_1h, kalshi_time_remaining
        )
        values["threshold_signed_distance"] = threshold_distance.signed_distance
        values["threshold_normalized_distance"] = threshold_distance.normalized_distance
        values["threshold_distance_over_sqrt_time"] = threshold_distance.distance_over_sqrt_time

        base_probability = None
        if (
            volatility_1h is not None
            and kalshi_time_remaining
            and inputs.market.comparator is not None
        ):
            if (
                inputs.market.comparator == Comparator.BETWEEN
                and inputs.market.threshold_high is not None
            ):
                base_probability = compute_between_probability(
                    current_price_point.price,
                    inputs.market.threshold,
                    inputs.market.threshold_high,
                    volatility_1h,
                    kalshi_time_remaining,
                )
            elif inputs.market.comparator != Comparator.BETWEEN:
                base_probability = compute_base_exceedance_probability(
                    current_price_point.price,
                    inputs.market.threshold,
                    volatility_1h,
                    kalshi_time_remaining,
                    inputs.market.comparator,
                )
        values["base_exceedance_probability"] = base_probability

        if base_probability is not None and kalshi_snapshot is not None:
            values["model_market_disagreement"] = compute_model_market_disagreement(
                base_probability, yes_mid_price(kalshi_snapshot)
            )

        if recent_slope is not None:
            values["convergence_velocity"] = compute_convergence_velocity(
                current_price_point.price, inputs.market.threshold, recent_slope
            )

        if kalshi_snapshot is not None and book is not None:
            binance_depth = compute_depth(book.bids) + compute_depth(book.asks)
            values["relative_liquidity"] = compute_relative_liquidity(
                compute_single_level_depth(kalshi_snapshot), binance_depth
            )

    if inputs.market.horizon_seconds and kalshi_time_remaining is not None:
        values["closeness_to_close"] = compute_closeness_to_close(
            kalshi_time_remaining, inputs.market.horizon_seconds
        )

    values["market_compatibility"] = inputs.market.compatibility

    serialized = _serialize(values)
    return FeatureVector(
        market_id=market_id,
        timestamp_decision=as_of,
        feature_version=FEATURE_VECTOR_VERSION,
        values=serialized,
        content_hash=_content_hash(serialized),
    )
