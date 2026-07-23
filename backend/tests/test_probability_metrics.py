from __future__ import annotations

import math
from decimal import Decimal

from app.domain.probability_metrics import brier_score, calibration_error, log_loss


def test_brier_score_empty_is_none() -> None:
    assert brier_score([]) is None


def test_brier_score_hand_calculation() -> None:
    pairs = [(Decimal("0.8"), True), (Decimal("0.3"), False)]
    # (0.8-1)^2 = 0.04 ; (0.3-0)^2 = 0.09 ; media = 0.065
    assert brier_score(pairs) == Decimal("0.065")


def test_log_loss_hand_calculation() -> None:
    pairs = [(Decimal("0.8"), True), (Decimal("0.3"), False)]
    expected = (-math.log(0.8) + -math.log(0.7)) / 2
    result = log_loss(pairs)
    assert result is not None
    assert abs(float(result) - expected) < 1e-9


def test_calibration_error_none_below_minimum_sample() -> None:
    pairs = [(Decimal("0.9"), True) for _ in range(9)]
    assert calibration_error(pairs) is None


def test_calibration_error_hand_calculation_across_two_bins() -> None:
    high_bin = [(Decimal("0.9"), i < 4) for i in range(5)]
    low_bin = [(Decimal("0.1"), i < 1) for i in range(5)]
    result = calibration_error(high_bin + low_bin)
    # Contenedor alto: predicho 0.9, observado 4/5=0.8 -> error 0.1
    # Contenedor bajo: predicho 0.1, observado 1/5=0.2 -> error 0.1
    assert result == Decimal("0.1")


def test_calibration_error_respects_custom_min_sample() -> None:
    pairs = [(Decimal("0.5"), True), (Decimal("0.5"), False)]
    assert calibration_error(pairs, min_sample=2) is not None
