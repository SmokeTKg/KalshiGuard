from __future__ import annotations

from decimal import Decimal

from app.config import Settings
from app.domain.enums import DataQualityLevel, DriftSeverity, MarketCompatibility, RiskLevel
from app.services.risk_assessment_service import RiskAssessmentService, RiskFactors


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _factors(**overrides: object) -> RiskFactors:
    defaults: dict[str, object] = dict(
        compatibility=MarketCompatibility.COMPATIBLE,
        data_quality=DataQualityLevel.GOOD,
        time_remaining_seconds=3600,
    )
    defaults.update(overrides)
    return RiskFactors(**defaults)  # type: ignore[arg-type]


def test_all_good_is_low_risk() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors())
    assert result.level == RiskLevel.LOW
    assert result.reasons == ()


def test_incompatible_market_is_high_risk() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(compatibility=MarketCompatibility.INCOMPATIBLE))
    assert result.level == RiskLevel.HIGH


def test_insufficient_quality_is_high_risk() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(data_quality=DataQualityLevel.INSUFFICIENT))
    assert result.level == RiskLevel.HIGH
    assert "INSUFFICIENT_DATA_QUALITY" in result.reasons


def test_too_close_to_expiration_is_high_risk() -> None:
    service = RiskAssessmentService(_settings(min_seconds_to_close=120))
    result = service.assess(_factors(time_remaining_seconds=60))
    assert result.level == RiskLevel.HIGH
    assert "TOO_CLOSE_TO_EXPIRATION" in result.reasons


def test_high_uncertainty_is_high_risk() -> None:
    service = RiskAssessmentService(_settings(max_allowed_uncertainty=0.10))
    result = service.assess(_factors(uncertainty=Decimal("0.20")))
    assert result.level == RiskLevel.HIGH
    assert "HIGH_UNCERTAINTY" in result.reasons


def test_acceptable_quality_alone_is_medium_not_high() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(data_quality=DataQualityLevel.ACCEPTABLE))
    assert result.level == RiskLevel.MEDIUM
    assert "ACCEPTABLE_QUALITY" in result.reasons


def test_elevated_volatility_regime_is_medium() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(volatility_regime=Decimal("3")))
    assert result.level == RiskLevel.MEDIUM
    assert "ELEVATED_VOLATILITY_REGIME" in result.reasons


def test_model_market_disagreement_is_medium() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(model_market_disagreement=Decimal("0.20")))
    assert result.level == RiskLevel.MEDIUM
    assert "MODEL_MARKET_DISAGREEMENT" in result.reasons


def test_horizon_too_far_is_medium() -> None:
    service = RiskAssessmentService(_settings(max_seconds_to_close=3600))
    result = service.assess(_factors(time_remaining_seconds=7200))
    assert result.level == RiskLevel.MEDIUM
    assert "HORIZON_TOO_FAR" in result.reasons


def test_high_risk_takes_priority_over_medium_conditions() -> None:
    service = RiskAssessmentService(_settings(min_seconds_to_close=120))
    result = service.assess(
        _factors(time_remaining_seconds=60, data_quality=DataQualityLevel.ACCEPTABLE)
    )
    assert result.level == RiskLevel.HIGH


def test_severe_drift_is_high_risk() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(drift_severity=DriftSeverity.SEVERE))
    assert result.level == RiskLevel.HIGH
    assert "DRIFT_DETECTED" in result.reasons


def test_minor_drift_is_medium_risk() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(drift_severity=DriftSeverity.MINOR))
    assert result.level == RiskLevel.MEDIUM
    assert "MINOR_DRIFT_DETECTED" in result.reasons


def test_no_drift_does_not_affect_risk() -> None:
    service = RiskAssessmentService(_settings())
    result = service.assess(_factors(drift_severity=DriftSeverity.NONE))
    assert result.level == RiskLevel.LOW
