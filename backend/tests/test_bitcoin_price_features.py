from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.features.bitcoin_price_features import (
    compute_candle_amplitude_pct,
    compute_distance_from_moving_average,
    compute_log_return,
    compute_moving_average,
    compute_range_position,
    compute_realized_volatility,
    compute_recent_slope,
    compute_return,
    compute_true_range,
    compute_volatility_regime_ratio,
)
from app.features.price_series import PricePoint, TemporalLeakError, ensure_no_future_data
from app.models.candle import Candle

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def _points(*pairs: tuple[int, str]) -> list[PricePoint]:
    return [PricePoint(timestamp=T0 + timedelta(seconds=s), price=Decimal(p)) for s, p in pairs]


def test_ensure_no_future_data_raises_on_leak() -> None:
    points = _points((0, "100"), (120, "110"))
    with pytest.raises(TemporalLeakError):
        ensure_no_future_data(points, T0 + timedelta(seconds=60))


def test_compute_return_simple_case() -> None:
    points = _points((0, "100"), (60, "110"))
    result = compute_return(points, T0 + timedelta(seconds=60), window_seconds=60)
    assert result == Decimal("0.10")


def test_compute_return_none_when_no_data_old_enough() -> None:
    points = _points((50, "100"))
    result = compute_return(points, T0 + timedelta(seconds=60), window_seconds=60)
    assert result is None


def test_compute_return_rejects_a_series_containing_future_data() -> None:
    # Toda función de variables exige que el llamador ya haya acotado la serie:
    # un punto posterior a as_of en la lista es un error de fuga, no algo que
    # se ignore silenciosamente (sección 20.4).
    points = _points((0, "100"), (60, "110"), (120, "999"))
    with pytest.raises(TemporalLeakError):
        compute_return(points, T0 + timedelta(seconds=60), window_seconds=60)


def test_compute_log_return() -> None:
    points = _points((0, "100"), (60, "110"))
    result = compute_log_return(points, T0 + timedelta(seconds=60), window_seconds=60)
    assert result is not None
    expected = Decimal("1.1").ln()
    assert abs(result - expected) < Decimal("0.0000001")


def test_compute_moving_average() -> None:
    points = _points((0, "100"), (30, "200"), (60, "300"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_moving_average(points, as_of, window_seconds=60)
    assert result == Decimal("200")


def test_compute_distance_from_moving_average() -> None:
    points = _points((0, "100"), (30, "200"), (60, "300"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_distance_from_moving_average(points, as_of, window_seconds=60)
    # media = 200, precio actual = 300 -> (300-200)/200 = 0.5
    assert result == Decimal("0.5")


def test_compute_range_position_normal_case() -> None:
    points = _points((0, "90"), (30, "110"), (60, "100"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_range_position(points, as_of, window_seconds=60)
    assert result is not None
    assert result.minimum == Decimal("90")
    assert result.maximum == Decimal("110")
    assert result.position == Decimal("0.5")  # (100-90)/(110-90)


def test_compute_range_position_flat_series_returns_none_position() -> None:
    points = _points((0, "100"), (30, "100"), (60, "100"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_range_position(points, as_of, window_seconds=60)
    assert result is not None
    assert result.position is None


def test_compute_recent_slope_perfectly_linear_series() -> None:
    # Precio sube exactamente 1 por segundo.
    points = _points((0, "100"), (30, "130"), (60, "160"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_recent_slope(points, as_of, window_seconds=60)
    assert result is not None
    assert abs(result - Decimal("1")) < Decimal("0.0001")


def test_compute_recent_slope_flat_series_is_zero() -> None:
    points = _points((0, "100"), (30, "100"), (60, "100"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_recent_slope(points, as_of, window_seconds=60)
    assert result == Decimal("0")


def test_compute_realized_volatility_needs_at_least_three_points() -> None:
    points = _points((0, "100"), (30, "101"))
    as_of = T0 + timedelta(seconds=30)
    assert compute_realized_volatility(points, as_of, window_seconds=30) is None


def test_compute_realized_volatility_zero_for_constant_price() -> None:
    points = _points((0, "100"), (10, "100"), (20, "100"), (30, "100"))
    as_of = T0 + timedelta(seconds=30)
    result = compute_realized_volatility(points, as_of, window_seconds=30)
    assert result == Decimal("0")


def test_compute_realized_volatility_matches_manual_calculation() -> None:
    # Retornos logarítmicos entre puntos consecutivos: ln(110/100), ln(100/110).
    points = _points((0, "100"), (30, "110"), (60, "100"))
    as_of = T0 + timedelta(seconds=60)
    result = compute_realized_volatility(points, as_of, window_seconds=60)
    assert result is not None

    r1 = (Decimal("110") / Decimal("100")).ln()
    r2 = (Decimal("100") / Decimal("110")).ln()
    mean = (r1 + r2) / 2
    variance = ((r1 - mean) ** 2 + (r2 - mean) ** 2) / 2
    expected = variance.sqrt()
    assert abs(result - expected) < Decimal("0.0000001")


def _candle(open_: str, high: str, low: str, close: str) -> Candle:
    return Candle(
        provider="binance",
        symbol="BTCUSDT",
        interval="1m",
        open_time=T0,
        open=Decimal(open_),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        volume=Decimal("1"),
    )


def test_true_range_without_previous_close_is_just_high_low() -> None:
    candle = _candle("100", "110", "95", "105")
    assert compute_true_range(candle, previous_close=None) == Decimal("15")


def test_true_range_captures_gap_from_previous_close() -> None:
    candle = _candle("100", "110", "95", "105")
    # Hueco grande: el cierre anterior (200) está muy por encima del rango de la vela.
    result = compute_true_range(candle, previous_close=Decimal("200"))
    assert result == Decimal("105")  # |low - previous_close| = |95-200| = 105


def test_candle_amplitude_pct() -> None:
    candle = _candle("100", "110", "90", "105")
    assert compute_candle_amplitude_pct(candle) == Decimal("0.2")  # (110-90)/100


def test_candle_amplitude_pct_none_when_open_is_zero() -> None:
    candle = _candle("0", "10", "0", "5")
    assert compute_candle_amplitude_pct(candle) is None


def test_volatility_regime_ratio_above_one_when_recent_vol_higher() -> None:
    # Ventana corta (últimos 20s) muy volátil; ventana larga (últimos 80s) más
    # tranquila en conjunto.
    points = _points(
        (0, "100"), (20, "100.1"), (40, "100"), (60, "100.2"), (70, "90"), (80, "110")
    )
    as_of = T0 + timedelta(seconds=80)
    result = compute_volatility_regime_ratio(
        points, as_of, short_window_seconds=20, long_window_seconds=80
    )
    assert result is not None
    assert result > Decimal("1")


def test_volatility_regime_ratio_none_when_not_enough_data() -> None:
    points = _points((0, "100"), (10, "101"))
    as_of = T0 + timedelta(seconds=10)
    assert compute_volatility_regime_ratio(points, as_of, 5, 10) is None
