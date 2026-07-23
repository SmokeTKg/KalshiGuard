"""Subconjunto de `FeatureVector.values` (fase 5) que se puede reconstruir
tanto en vivo (decisión real) como de forma retroactiva a partir de datos
históricos a granel (velas de Binance + velas de Kalshi de un mercado ya
liquidado).

Un modelo entrenado solo puede usar variables que existan en **ambos**
mundos. El libro de órdenes de Binance y el de Kalshi solo existen en vivo —
ninguno de los dos proveedores expone su historial de libro de órdenes por
API pública — así que cualquier variable derivada de ellos queda fuera de
este conjunto, aunque `DecisionOrchestrator` (fase 6) sí la calcule y la
persista en cada `FeatureVector` real:

- `binance_spread_bps`, `binance_imbalance`, `binance_microprice_distance_bps`,
  `binance_bid_depth`, `binance_ask_depth`: requieren el libro de Binance en
  vivo (`OrderBookState`).
- `wall_pressure_score`, `wall_persistence_bid`, `wall_persistence_ask`:
  ídem, requieren una serie de instantáneas del libro.
- `kalshi_depth`: las velas de Kalshi (`GET .../candlesticks`) no incluyen
  tamaño de la mejor oferta/demanda, solo el precio — reconstruirla
  históricamente daría siempre 0, sin ninguna señal real que aprender.
- `relative_liquidity`: se calcula a partir de `kalshi_depth` y la
  profundidad de Binance, ambas no disponibles históricamente.
- `market_compatibility`: constante (siempre `COMPATIBLE`) en el conjunto de
  entrenamiento por construcción — no aporta información para distinguir
  ejemplos entre sí.

Ver `docs/VALIDACION_MODELOS.md` para el detalle completo de esta limitación.
"""

from __future__ import annotations

TRAINABLE_FEATURE_KEYS: tuple[str, ...] = (
    "btc_return_5s",
    "btc_return_15s",
    "btc_return_30s",
    "btc_return_1m",
    "btc_return_3m",
    "btc_return_5m",
    "btc_return_15m",
    "btc_volatility_1h",
    "btc_volatility_5m",
    "btc_volatility_regime",
    "btc_moving_average_distance_15m",
    "btc_range_position_1h",
    "btc_recent_slope_5m",
    "kalshi_yes_mid",
    "kalshi_spread",
    "kalshi_consistency_gap",
    "kalshi_distance_to_extremes",
    "kalshi_return_5m",
    "kalshi_volatility_15m",
    "kalshi_time_remaining_seconds",
    "threshold_signed_distance",
    "threshold_normalized_distance",
    "threshold_distance_over_sqrt_time",
    "base_exceedance_probability",
    "model_market_disagreement",
    "convergence_velocity",
    "closeness_to_close",
)
