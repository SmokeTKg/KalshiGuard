from __future__ import annotations

from decimal import Decimal

from app.domain.enums import Comparator
from app.features.cross_features import (
    compute_base_exceedance_probability,
    compute_between_probability,
    compute_closeness_to_close,
    compute_convergence_velocity,
    compute_distance_to_threshold,
    compute_model_market_disagreement,
    compute_relative_liquidity,
    compute_threshold_distance,
)


def test_distance_to_threshold_signed() -> None:
    assert compute_distance_to_threshold(Decimal("105"), Decimal("100")) == Decimal("5")
    assert compute_distance_to_threshold(Decimal("95"), Decimal("100")) == Decimal("-5")


def test_threshold_distance_normalizes_by_price_and_volatility() -> None:
    result = compute_threshold_distance(
        current_price=Decimal("100"),
        threshold=Decimal("110"),
        volatility_per_second=Decimal("0.001"),
        time_remaining_seconds=100,
    )
    assert result.signed_distance == Decimal("-10")
    assert result.normalized_distance == Decimal("-10") / (Decimal("100") * Decimal("0.001"))
    assert result.distance_over_sqrt_time is not None


def test_threshold_distance_handles_missing_inputs() -> None:
    result = compute_threshold_distance(
        current_price=Decimal("100"),
        threshold=Decimal("110"),
        volatility_per_second=None,
        time_remaining_seconds=None,
    )
    assert result.normalized_distance is None
    assert result.distance_over_sqrt_time is None


class TestExceedanceProbability:
    def test_at_the_money_is_approximately_one_half(self) -> None:
        prob = compute_base_exceedance_probability(
            current_price=Decimal("100"),
            threshold=Decimal("100"),
            volatility_per_second=Decimal("0.001"),
            time_remaining_seconds=100,
            comparator=Comparator.GREATER_THAN,
        )
        assert prob is not None
        assert abs(prob - Decimal("0.5")) < Decimal("0.0001")

    def test_matches_manual_normal_cdf_calculation(self) -> None:
        prob = compute_base_exceedance_probability(
            current_price=Decimal("100"),
            threshold=Decimal("110"),
            volatility_per_second=Decimal("0.01"),
            time_remaining_seconds=100,
            comparator=Comparator.GREATER_THAN,
        )
        assert prob is not None
        # Valor calculado independientemente (ver docstring del módulo): d≈0.9531,
        # probabilidad de superar el umbral ≈ 0.1703.
        assert abs(prob - Decimal("0.17026924760728068")) < Decimal("0.0000001")

    def test_greater_than_and_less_than_are_complementary(self) -> None:
        kwargs = dict(
            current_price=Decimal("100"),
            threshold=Decimal("110"),
            volatility_per_second=Decimal("0.01"),
            time_remaining_seconds=100,
        )
        above = compute_base_exceedance_probability(comparator=Comparator.GREATER_THAN, **kwargs)
        below = compute_base_exceedance_probability(comparator=Comparator.LESS_THAN, **kwargs)
        assert above is not None
        assert below is not None
        assert abs((above + below) - Decimal("1")) < Decimal("0.0000001")

    def test_higher_volatility_increases_probability_of_reaching_a_distant_threshold(self) -> None:
        low_vol = compute_base_exceedance_probability(
            current_price=Decimal("100"),
            threshold=Decimal("150"),
            volatility_per_second=Decimal("0.0005"),
            time_remaining_seconds=100,
            comparator=Comparator.GREATER_THAN,
        )
        high_vol = compute_base_exceedance_probability(
            current_price=Decimal("100"),
            threshold=Decimal("150"),
            volatility_per_second=Decimal("0.01"),
            time_remaining_seconds=100,
            comparator=Comparator.GREATER_THAN,
        )
        assert low_vol is not None
        assert high_vol is not None
        assert high_vol > low_vol

    def test_between_comparator_is_not_supported(self) -> None:
        prob = compute_base_exceedance_probability(
            current_price=Decimal("100"),
            threshold=Decimal("110"),
            volatility_per_second=Decimal("0.01"),
            time_remaining_seconds=100,
            comparator=Comparator.BETWEEN,
        )
        assert prob is None

    def test_none_for_non_positive_inputs(self) -> None:
        assert (
            compute_base_exceedance_probability(
                Decimal("-1"), Decimal("100"), Decimal("0.01"), 100, Comparator.GREATER_THAN
            )
            is None
        )
        assert (
            compute_base_exceedance_probability(
                Decimal("100"), Decimal("100"), Decimal("0.01"), 0, Comparator.GREATER_THAN
            )
            is None
        )
        assert (
            compute_base_exceedance_probability(
                Decimal("100"), Decimal("100"), Decimal("0"), 100, Comparator.GREATER_THAN
            )
            is None
        )


class TestBetweenProbability:
    """La mayoría de los mercados reales de Kalshi para Bitcoin son de rango
    (`Comparator.BETWEEN`) — sin esta referencia, el motor inicial no podría
    calcular ninguna probabilidad para casi ningún mercado real."""

    def test_price_centered_in_a_wide_range_is_likely_to_stay_inside(self) -> None:
        prob = compute_between_probability(
            current_price=Decimal("100"),
            threshold_low=Decimal("50"),
            threshold_high=Decimal("200"),
            volatility_per_second=Decimal("0.0001"),
            time_remaining_seconds=100,
        )
        assert prob is not None
        assert prob > Decimal("0.9")

    def test_price_far_outside_the_range_is_unlikely_to_land_inside(self) -> None:
        prob = compute_between_probability(
            current_price=Decimal("500"),
            threshold_low=Decimal("50"),
            threshold_high=Decimal("100"),
            volatility_per_second=Decimal("0.0001"),
            time_remaining_seconds=100,
        )
        assert prob is not None
        assert prob < Decimal("0.01")

    def test_higher_volatility_reduces_probability_of_staying_in_a_narrow_range(self) -> None:
        low_vol = compute_between_probability(
            current_price=Decimal("100"),
            threshold_low=Decimal("95"),
            threshold_high=Decimal("105"),
            volatility_per_second=Decimal("0.0005"),
            time_remaining_seconds=100,
        )
        high_vol = compute_between_probability(
            current_price=Decimal("100"),
            threshold_low=Decimal("95"),
            threshold_high=Decimal("105"),
            volatility_per_second=Decimal("0.01"),
            time_remaining_seconds=100,
        )
        assert low_vol is not None
        assert high_vol is not None
        assert high_vol < low_vol

    def test_none_when_threshold_high_is_not_above_threshold_low(self) -> None:
        assert (
            compute_between_probability(
                current_price=Decimal("100"),
                threshold_low=Decimal("100"),
                threshold_high=Decimal("100"),
                volatility_per_second=Decimal("0.01"),
                time_remaining_seconds=100,
            )
            is None
        )

    def test_none_for_non_positive_inputs(self) -> None:
        assert (
            compute_between_probability(
                Decimal("-1"), Decimal("50"), Decimal("100"), Decimal("0.01"), 100
            )
            is None
        )
        assert (
            compute_between_probability(
                Decimal("100"), Decimal("50"), Decimal("100"), Decimal("0.01"), 0
            )
            is None
        )
        assert (
            compute_between_probability(
                Decimal("100"), Decimal("50"), Decimal("100"), Decimal("0"), 100
            )
            is None
        )


def test_convergence_velocity_positive_when_moving_toward_threshold_from_below() -> None:
    result = compute_convergence_velocity(
        current_price=Decimal("90"), threshold=Decimal("100"), price_slope_per_second=Decimal("1")
    )
    assert result == Decimal("1")


def test_convergence_velocity_negative_when_moving_away_from_threshold() -> None:
    # Precio por debajo del umbral pero cayendo (pendiente negativa) -> se aleja.
    result = compute_convergence_velocity(
        current_price=Decimal("90"), threshold=Decimal("100"), price_slope_per_second=Decimal("-1")
    )
    assert result == Decimal("-1")


def test_convergence_velocity_from_above_threshold() -> None:
    # Por encima del umbral y cayendo -> se acerca (converge).
    result = compute_convergence_velocity(
        current_price=Decimal("110"), threshold=Decimal("100"), price_slope_per_second=Decimal("-2")
    )
    assert result == Decimal("2")


def test_convergence_velocity_zero_at_threshold() -> None:
    result = compute_convergence_velocity(
        current_price=Decimal("100"), threshold=Decimal("100"), price_slope_per_second=Decimal("5")
    )
    assert result == Decimal("0")


def test_relative_liquidity() -> None:
    result = compute_relative_liquidity(kalshi_depth=Decimal("50"), binance_depth=Decimal("200"))
    assert result == Decimal("0.25")


def test_relative_liquidity_none_when_binance_depth_zero() -> None:
    assert compute_relative_liquidity(Decimal("50"), Decimal("0")) is None


def test_model_market_disagreement() -> None:
    result = compute_model_market_disagreement(Decimal("0.60"), Decimal("0.55"))
    assert result == Decimal("0.05")


def test_closeness_to_close_bounds() -> None:
    assert compute_closeness_to_close(3600, 3600) == Decimal("1")
    assert compute_closeness_to_close(0, 3600) == Decimal("0")
    assert compute_closeness_to_close(1800, 3600) == Decimal("0.5")


def test_closeness_to_close_none_for_invalid_horizon() -> None:
    assert compute_closeness_to_close(100, 0) is None
