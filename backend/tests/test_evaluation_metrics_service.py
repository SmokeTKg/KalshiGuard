from __future__ import annotations

import math
from decimal import Decimal

from app.domain.enums import (
    DataQualityLevel,
    FavoredSide,
    OperationalOutcome,
    ResolutionStatus,
    RiskLevel,
)
from app.models.decision_record import DecisionRecord
from app.services.evaluation_metrics_service import EvaluationMetricsService


def _record(
    *,
    resolved: bool = True,
    resolution_status: ResolutionStatus = ResolutionStatus.PENDING,
    official_outcome: str | None = None,
    probability_estimated: Decimal | None = None,
) -> DecisionRecord:
    return DecisionRecord(
        market_id=1,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=DataQualityLevel.GOOD,
        reasons=[],
        resolved=resolved,
        resolution_status=resolution_status,
        official_outcome=official_outcome,
        probability_estimated=probability_estimated,
    )


def test_empty_input_returns_none_for_every_metric() -> None:
    metrics = EvaluationMetricsService().compute([])
    assert metrics.sample_size == 0
    assert metrics.hit_rate is None
    assert metrics.abstention_rate is None
    assert metrics.coverage is None
    assert metrics.brier_score is None
    assert metrics.log_loss is None
    assert metrics.calibration_error is None


def test_ignores_unresolved_records() -> None:
    records = [
        _record(resolved=False),
        _record(resolved=True, resolution_status=ResolutionStatus.HIT),
    ]
    metrics = EvaluationMetricsService().compute(records)
    assert metrics.sample_size == 1


def test_counts_hits_misses_and_abstentions() -> None:
    records = [
        _record(resolution_status=ResolutionStatus.HIT),
        _record(resolution_status=ResolutionStatus.HIT),
        _record(resolution_status=ResolutionStatus.MISS),
        _record(resolution_status=ResolutionStatus.ABSTENTION),
    ]
    metrics = EvaluationMetricsService().compute(records)
    assert metrics.sample_size == 4
    assert metrics.hit_count == 2
    assert metrics.miss_count == 1
    assert metrics.abstention_count == 1
    assert metrics.hit_rate == Decimal(2) / Decimal(3)
    assert metrics.abstention_rate == Decimal(1) / Decimal(4)
    assert metrics.coverage == Decimal(3) / Decimal(4)


def test_hit_rate_is_none_when_every_record_is_an_abstention() -> None:
    records = [_record(resolution_status=ResolutionStatus.ABSTENTION) for _ in range(3)]
    metrics = EvaluationMetricsService().compute(records)
    assert metrics.hit_rate is None
    assert metrics.abstention_rate == Decimal(1)
    assert metrics.coverage == Decimal(0)


def test_brier_score_matches_hand_calculation() -> None:
    records = [
        _record(
            resolution_status=ResolutionStatus.HIT,
            official_outcome=FavoredSide.YES.value,
            probability_estimated=Decimal("0.8"),
        ),
        _record(
            resolution_status=ResolutionStatus.MISS,
            official_outcome=FavoredSide.NO.value,
            probability_estimated=Decimal("0.3"),
        ),
    ]
    metrics = EvaluationMetricsService().compute(records)
    # (0.8-1)^2 = 0.04 ; (0.3-0)^2 = 0.09 ; media = 0.065
    assert metrics.brier_score == Decimal("0.065")
    assert metrics.probability_sample_size == 2


def test_log_loss_matches_hand_calculation() -> None:
    records = [
        _record(
            official_outcome=FavoredSide.YES.value,
            probability_estimated=Decimal("0.8"),
        ),
        _record(
            official_outcome=FavoredSide.NO.value,
            probability_estimated=Decimal("0.3"),
        ),
    ]
    metrics = EvaluationMetricsService().compute(records)
    expected = (-math.log(0.8) + -math.log(0.7)) / 2
    assert metrics.log_loss is not None
    assert abs(float(metrics.log_loss) - expected) < 1e-9


def test_records_without_a_probability_do_not_count_toward_brier_or_log_loss() -> None:
    records = [
        _record(
            resolution_status=ResolutionStatus.ABSTENTION, official_outcome=FavoredSide.YES.value
        ),
        _record(
            official_outcome=FavoredSide.YES.value,
            probability_estimated=Decimal("0.8"),
        ),
    ]
    metrics = EvaluationMetricsService().compute(records)
    assert metrics.probability_sample_size == 1


def test_calibration_error_is_none_below_the_minimum_sample() -> None:
    records = [
        _record(official_outcome=FavoredSide.YES.value, probability_estimated=Decimal("0.9"))
        for _ in range(9)
    ]
    metrics = EvaluationMetricsService().compute(records)
    assert metrics.calibration_error is None


def test_calibration_error_matches_hand_calculation_across_two_bins() -> None:
    high_bin = [
        _record(
            official_outcome=(FavoredSide.YES.value if i < 4 else FavoredSide.NO.value),
            probability_estimated=Decimal("0.9"),
        )
        for i in range(5)
    ]
    low_bin = [
        _record(
            official_outcome=(FavoredSide.YES.value if i < 1 else FavoredSide.NO.value),
            probability_estimated=Decimal("0.1"),
        )
        for i in range(5)
    ]
    metrics = EvaluationMetricsService().compute(high_bin + low_bin)
    # Contenedor alto: predicho 0.9, observado 4/5=0.8 -> error 0.1
    # Contenedor bajo: predicho 0.1, observado 1/5=0.2 -> error 0.1
    # Promedio ponderado (5 y 5 observaciones): 0.1
    assert metrics.calibration_error == Decimal("0.1")
