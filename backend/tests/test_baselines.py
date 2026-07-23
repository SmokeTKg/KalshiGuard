from __future__ import annotations

from datetime import UTC, datetime

from app.domain.enums import EventType
from app.ml.baselines import (
    HistoricalFrequencyBaseline,
    market_implied_probability,
    segment_by_event_type,
    segment_by_horizon_bucket,
)
from app.ml.dataset import TrainingExample

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _example(
    *,
    label_yes: bool,
    market_probability: float | None = 0.5,
    event_type: EventType = EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
    horizon_seconds: int = 3600,
) -> TrainingExample:
    return TrainingExample(
        ticker="T",
        decision_time=T0,
        close_time=T0,
        horizon_seconds=horizon_seconds,
        event_type=event_type,
        label_yes=label_yes,
        market_probability=market_probability,
        features={},
    )


def test_market_implied_probability_passes_through() -> None:
    example = _example(label_yes=True, market_probability=0.42)
    assert market_implied_probability(example) == 0.42


def test_market_implied_probability_none_when_unavailable() -> None:
    example = _example(label_yes=True, market_probability=None)
    assert market_implied_probability(example) is None


def test_historical_frequency_baseline_matches_hand_calculation() -> None:
    train = [
        _example(label_yes=True, event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE),
        _example(label_yes=True, event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE),
        _example(label_yes=False, event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE),
        _example(label_yes=False, event_type=EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE),
    ]
    baseline = HistoricalFrequencyBaseline.fit(train, segment_by_event_type)

    # Segmento "PRICE_ABOVE_THRESHOLD_AT_CLOSE": 2 de 3 son SÍ -> 2/3.
    above_example = _example(label_yes=True, event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE)
    assert baseline.predict(above_example) == 2 / 3

    # Segmento "PRICE_BELOW_THRESHOLD_AT_CLOSE": 0 de 1 son SÍ -> 0.
    below_example = _example(label_yes=False, event_type=EventType.PRICE_BELOW_THRESHOLD_AT_CLOSE)
    assert baseline.predict(below_example) == 0.0


def test_historical_frequency_baseline_falls_back_to_overall_for_unseen_segment() -> None:
    train = [
        _example(label_yes=True, event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE),
        _example(label_yes=False, event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE),
    ]
    baseline = HistoricalFrequencyBaseline.fit(train, segment_by_event_type)
    unseen = _example(label_yes=True, event_type=EventType.PRICE_WITHIN_RANGE)
    assert baseline.predict(unseen) == baseline.overall_frequency == 0.5


def test_historical_frequency_baseline_empty_training_set() -> None:
    baseline = HistoricalFrequencyBaseline.fit([], segment_by_event_type)
    example = _example(label_yes=True)
    assert baseline.predict(example) == 0.5


def test_segment_by_horizon_bucket() -> None:
    assert segment_by_horizon_bucket(_example(label_yes=True, horizon_seconds=1800)) == "<=1h"
    assert segment_by_horizon_bucket(_example(label_yes=True, horizon_seconds=3 * 3600)) == "1-6h"
    assert segment_by_horizon_bucket(_example(label_yes=True, horizon_seconds=12 * 3600)) == "6-24h"
    assert segment_by_horizon_bucket(_example(label_yes=True, horizon_seconds=48 * 3600)) == ">24h"
