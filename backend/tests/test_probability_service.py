from __future__ import annotations

from decimal import Decimal

from app.services.probability_service import (
    ModelPrediction,
    NoChampionModel,
    ProbabilityService,
)


class _StubModel:
    def __init__(self, prediction: ModelPrediction | None) -> None:
        self._prediction = prediction

    def predict(self, feature_values: dict) -> ModelPrediction | None:
        return self._prediction


def test_no_champion_model_is_never_available() -> None:
    service = ProbabilityService(NoChampionModel())
    result = service.assess({})
    assert result.available is False
    assert result.probability_yes is None
    assert "NO_CHAMPION_MODEL" in result.warnings


def test_assessment_derives_complementary_probability_and_interval() -> None:
    prediction = ModelPrediction(
        probability_yes=Decimal("0.65"),
        uncertainty=Decimal("0.08"),
        model_version="v1",
        calibration_status="CALIBRATED",
    )
    service = ProbabilityService(_StubModel(prediction))

    result = service.assess({})

    assert result.available is True
    assert result.probability_yes == Decimal("0.65")
    assert result.probability_no == Decimal("0.35")
    assert result.interval_lower == Decimal("0.57")
    assert result.interval_upper == Decimal("0.73")
    assert result.model_version == "v1"
    assert result.warnings == ()


def test_interval_is_clamped_to_unit_range() -> None:
    prediction = ModelPrediction(
        probability_yes=Decimal("0.95"),
        uncertainty=Decimal("0.20"),
        model_version="v1",
        calibration_status="CALIBRATED",
    )
    service = ProbabilityService(_StubModel(prediction))

    result = service.assess({})

    assert result.interval_upper == Decimal("1")
    assert result.interval_lower == Decimal("0.75")
