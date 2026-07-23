"""Prueba de integración de `build_feature_vector`: une los siete módulos de
variables (secciones 16-19) en un único vector versionado, con datos
realistas construidos a mano (no simulados de producción, pero con la forma
exacta de los objetos reales del dominio y de la persistencia)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, PriceDirection
from app.features.feature_vector_builder import (
    FEATURE_VECTOR_VERSION,
    FeatureVectorInputs,
    build_feature_vector,
)
from app.features.orderbook_features import OrderBookState
from app.features.price_series import PricePoint
from app.models.market_snapshot import MarketSnapshot

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
CLOSE_TIME = T0 + timedelta(hours=1)


def _price_points() -> list[PricePoint]:
    # Serie ascendente y razonablemente ruidosa durante la última hora.
    base = T0 - timedelta(hours=1)
    prices = ["99000", "99200", "99100", "99500", "99800", "99700", "100000"]
    return [
        PricePoint(timestamp=base + timedelta(minutes=10 * i), price=Decimal(p))
        for i, p in enumerate(prices)
    ]


def _market(**overrides: object) -> NormalizedMarket:
    defaults: dict[str, object] = dict(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100500"),
        threshold_high=None,
        window_start=T0 - timedelta(hours=1),
        window_end=CLOSE_TIME,
        resolution_source="CF Benchmarks BRTI",
        favorable_direction_yes=PriceDirection.UP,
        favorable_direction_no=PriceDirection.DOWN,
        horizon_seconds=7200,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    defaults.update(overrides)
    return NormalizedMarket(**defaults)  # type: ignore[arg-type]


def _kalshi_snapshot(timestamp: datetime, **overrides: object) -> MarketSnapshot:
    defaults: dict[str, object] = dict(
        market_id=1,
        provider_timestamp=timestamp,
        received_timestamp=timestamp,
        yes_bid=Decimal("0.30"),
        yes_ask=Decimal("0.35"),
        no_bid=Decimal("0.65"),
        no_ask=Decimal("0.70"),
        yes_bid_size=Decimal("100"),
        yes_ask_size=Decimal("120"),
        last_price=Decimal("0.32"),
        volume=Decimal("500"),
        open_interest=Decimal("200"),
        spread=Decimal("0.05"),
        depth=Decimal("220"),
        content_hash="x",
    )
    defaults.update(overrides)
    return MarketSnapshot(**defaults)  # type: ignore[arg-type]


def _order_book() -> OrderBookState:
    return OrderBookState(
        bids=((Decimal("99999"), Decimal("2")), (Decimal("99998"), Decimal("1"))),
        asks=((Decimal("100001"), Decimal("1.5")), (Decimal("100002"), Decimal("1"))),
    )


class TestBuildFeatureVectorBasics:
    def test_records_the_feature_version_and_market_id(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        vector = build_feature_vector(market_id=42, inputs=inputs)
        assert vector.market_id == 42
        assert vector.feature_version == FEATURE_VECTOR_VERSION
        assert vector.timestamp_decision == T0

    def test_content_hash_is_deterministic_for_identical_inputs(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        first = build_feature_vector(1, inputs)
        second = build_feature_vector(1, inputs)
        assert first.content_hash == second.content_hash

    def test_content_hash_changes_when_inputs_change(self) -> None:
        inputs_a = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        different_points = [PricePoint(timestamp=T0, price=Decimal("1"))]
        inputs_b = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=different_points
        )
        assert (
            build_feature_vector(1, inputs_a).content_hash
            != build_feature_vector(1, inputs_b).content_hash
        )

    def test_all_values_are_json_serializable(self) -> None:
        import json

        inputs = FeatureVectorInputs(
            as_of=T0,
            market=_market(),
            binance_price_points=_price_points(),
            binance_order_book=_order_book(),
            kalshi_snapshot=_kalshi_snapshot(T0),
        )
        vector = build_feature_vector(1, inputs)
        json.dumps(vector.values)  # no debe lanzar


class TestBitcoinFeaturesArePopulated:
    def test_standard_returns_present(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        vector = build_feature_vector(1, inputs)
        assert "btc_return_5m" in vector.values
        assert "btc_return_15m" in vector.values

    def test_no_data_yields_null_features_not_errors(self) -> None:
        inputs = FeatureVectorInputs(as_of=T0, market=_market(), binance_price_points=[])
        vector = build_feature_vector(1, inputs)
        assert vector.values["btc_return_1m"] is None
        assert vector.values["btc_volatility_1h"] is None


class TestCrossFeaturesConnectEverything:
    def test_threshold_distance_and_base_probability_use_real_current_price(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0,
            market=_market(),  # umbral 100500, precio actual (última obs) 100000
            binance_price_points=_price_points(),
            kalshi_snapshot=_kalshi_snapshot(T0),
        )
        vector = build_feature_vector(1, inputs)
        # signed_distance = precio_actual - umbral = 100000 - 100500 = -500
        assert vector.values["threshold_signed_distance"] == "-500"
        assert vector.values["base_exceedance_probability"] is not None

    def test_model_market_disagreement_uses_kalshi_yes_mid(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0,
            market=_market(),
            binance_price_points=_price_points(),
            kalshi_snapshot=_kalshi_snapshot(T0),
        )
        vector = build_feature_vector(1, inputs)
        assert "model_market_disagreement" in vector.values

    def test_relative_liquidity_combines_kalshi_and_binance_depth(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0,
            market=_market(),
            binance_price_points=_price_points(),
            binance_order_book=_order_book(),
            kalshi_snapshot=_kalshi_snapshot(T0),
        )
        vector = build_feature_vector(1, inputs)
        kalshi_depth = Decimal("220")
        binance_depth = Decimal("2") + Decimal("1") + Decimal("1.5") + Decimal("1")
        assert vector.values["relative_liquidity"] == str(kalshi_depth / binance_depth)

    def test_closeness_to_close_uses_market_horizon(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        vector = build_feature_vector(1, inputs)
        # tiempo_restante = 3600s (close_time - as_of), horizonte = 7200s -> 0.5
        assert vector.values["closeness_to_close"] == str(Decimal("0.5"))

    def test_market_compatibility_is_passed_through(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        vector = build_feature_vector(1, inputs)
        assert vector.values["market_compatibility"] == MarketCompatibility.COMPATIBLE.value

    def test_no_kalshi_data_gracefully_omits_dependent_features(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0, market=_market(), binance_price_points=_price_points()
        )
        vector = build_feature_vector(1, inputs)
        assert "model_market_disagreement" not in vector.values
        assert "kalshi_yes_mid" not in vector.values


class TestOrderBookAndWallFeatures:
    def test_orderbook_features_present_when_book_supplied(self) -> None:
        inputs = FeatureVectorInputs(
            as_of=T0,
            market=_market(),
            binance_price_points=_price_points(),
            binance_order_book=_order_book(),
        )
        vector = build_feature_vector(1, inputs)
        assert "binance_spread_bps" in vector.values
        assert "wall_pressure_score" in vector.values

    def test_wall_persistence_present_when_history_supplied(self) -> None:
        history = [_order_book(), _order_book()]
        inputs = FeatureVectorInputs(
            as_of=T0,
            market=_market(),
            binance_price_points=_price_points(),
            binance_order_book_history=history,
        )
        vector = build_feature_vector(1, inputs)
        assert "wall_persistence_bid" in vector.values
        assert "wall_persistence_ask" in vector.values
