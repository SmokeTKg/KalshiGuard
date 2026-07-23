from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain.entities import NormalizedMarket
from app.domain.enums import (
    Comparator,
    DataQualityLevel,
    DriftSeverity,
    EventType,
    FavoredSide,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
    ResolutionStatus,
    RiskLevel,
)
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.drift_detection_service import DriftDetectionService

NOW = datetime(2026, 3, 1, tzinfo=UTC)


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


async def _create_market(session: AsyncSession, ticker: str, status: MarketStatus) -> int:
    normalized = NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=None,
        window_end=None,
        resolution_source="Kalshi",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    market = await MarketRepository(session).upsert(
        external_ticker=ticker,
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=status,
        normalized=normalized,
    )
    return market.id


async def _create_decision(
    session: AsyncSession,
    market_id: int,
    timestamp: datetime,
    *,
    resolution_status: ResolutionStatus = ResolutionStatus.PENDING,
    data_quality: DataQualityLevel = DataQualityLevel.GOOD,
    probability_estimated: Decimal | None = None,
    official_outcome_yes: bool | None = None,
) -> None:
    repo = DecisionRecordRepository(session)
    record = await repo.create(
        market_id=market_id,
        timestamp_decision=timestamp,
        outcome=OperationalOutcome.VALIDATING,
        risk=RiskLevel.LOW,
        data_quality=data_quality,
        reasons=["NO_CHAMPION_MODEL"],
        probability_estimated=probability_estimated,
    )
    if resolution_status != ResolutionStatus.PENDING:
        record.resolved = True
        record.resolution_status = resolution_status
        if official_outcome_yes is not None:
            record.official_outcome = (
                FavoredSide.YES.value if official_outcome_yes else FavoredSide.NO.value
            )
        await session.flush()


async def test_only_market_frequency_signals_with_an_otherwise_empty_database(
    db_session: AsyncSession,
) -> None:
    """Sin ningún mercado abierto, `MARKET_FREQUENCY` marca `SEVERE`
    honestamente (cero mercados es una señal real, no un caso "sin datos") —
    las demás señales, que sí dependen de un historial de decisiones, quedan
    en `NONE` por falta de muestra."""

    service = DriftDetectionService(db_session, _settings())
    assessment = await service.assess(NOW)
    by_name = {s.name: s.severity for s in assessment.signals}
    assert by_name["MARKET_FREQUENCY"] == DriftSeverity.SEVERE
    assert by_name["CALIBRATION"] == DriftSeverity.NONE
    assert by_name["ABSTENTION_RATE"] == DriftSeverity.NONE
    assert by_name["DATA_QUALITY"] == DriftSeverity.NONE
    assert assessment.overall_severity == DriftSeverity.SEVERE


async def test_calibration_drift_severe_when_recent_brier_much_worse(
    db_session: AsyncSession,
) -> None:
    settings = _settings(drift_min_sample_size=5)
    registry = ModelRegistryRepository(db_session)
    candidate = await registry.register_candidate(
        version="v1",
        algorithm="logistic_regression_calibrated",
        training_run_id=None,
        feature_names=["btc_return_5m"],
        metrics={"mean_brier_score": 0.05},
        artifact_path="data/models/v1.joblib",
        artifact_hash="deadbeef",
        trained_at=NOW - timedelta(days=10),
    )
    await registry.promote_to_champion(
        candidate, reason="prueba", promoted_at=NOW - timedelta(days=10)
    )

    market_id = await _create_market(db_session, "KXBTC-A", MarketStatus.CLOSED)
    # Predicciones consistentemente equivocadas: probabilidad alta cuando el
    # resultado real fue NO -> Brier alto.
    for i in range(6):
        await _create_decision(
            db_session,
            market_id,
            NOW - timedelta(hours=i),
            resolution_status=ResolutionStatus.MISS,
            probability_estimated=Decimal("0.9"),
            official_outcome_yes=False,
        )
    await db_session.commit()

    service = DriftDetectionService(db_session, settings)
    assessment = await service.assess(NOW)
    calibration = next(s for s in assessment.signals if s.name == "CALIBRATION")
    assert calibration.severity == DriftSeverity.SEVERE
    assert assessment.overall_severity == DriftSeverity.SEVERE


async def test_calibration_drift_none_when_champion_matches_recent_performance(
    db_session: AsyncSession,
) -> None:
    settings = _settings(drift_min_sample_size=5)
    registry = ModelRegistryRepository(db_session)
    candidate = await registry.register_candidate(
        version="v1",
        algorithm="logistic_regression_calibrated",
        training_run_id=None,
        feature_names=["btc_return_5m"],
        metrics={"mean_brier_score": 0.25},
        artifact_path="data/models/v1.joblib",
        artifact_hash="deadbeef",
        trained_at=NOW - timedelta(days=10),
    )
    await registry.promote_to_champion(
        candidate, reason="prueba", promoted_at=NOW - timedelta(days=10)
    )

    market_id = await _create_market(db_session, "KXBTC-A", MarketStatus.CLOSED)
    # p=0.5 siempre: Brier = 0.25 exactamente, igual que el entrenamiento.
    for i in range(6):
        await _create_decision(
            db_session,
            market_id,
            NOW - timedelta(hours=i),
            resolution_status=ResolutionStatus.HIT,
            probability_estimated=Decimal("0.5"),
            official_outcome_yes=True,
        )
    await db_session.commit()

    service = DriftDetectionService(db_session, settings)
    assessment = await service.assess(NOW)
    calibration = next(s for s in assessment.signals if s.name == "CALIBRATION")
    assert calibration.severity == DriftSeverity.NONE


async def test_abstention_rate_drift_severe(db_session: AsyncSession) -> None:
    settings = _settings(drift_min_sample_size=5)
    market_id = await _create_market(db_session, "KXBTC-A", MarketStatus.CLOSED)

    # Ventana base (hace 10-20 días): abstención baja.
    for i in range(10):
        status = ResolutionStatus.ABSTENTION if i == 0 else ResolutionStatus.HIT
        await _create_decision(
            db_session, market_id, NOW - timedelta(days=15, hours=i), resolution_status=status
        )
    # Ventana reciente (últimos 3 días): abstención alta.
    for i in range(10):
        status = ResolutionStatus.HIT if i == 0 else ResolutionStatus.ABSTENTION
        await _create_decision(
            db_session, market_id, NOW - timedelta(hours=i), resolution_status=status
        )
    await db_session.commit()

    service = DriftDetectionService(db_session, settings)
    assessment = await service.assess(NOW)
    abstention = next(s for s in assessment.signals if s.name == "ABSTENTION_RATE")
    assert abstention.severity == DriftSeverity.SEVERE


async def test_market_frequency_severe_when_no_open_markets(db_session: AsyncSession) -> None:
    service = DriftDetectionService(db_session, _settings())
    assessment = await service.assess(NOW)
    frequency = next(s for s in assessment.signals if s.name == "MARKET_FREQUENCY")
    assert frequency.severity == DriftSeverity.SEVERE


async def test_market_frequency_none_when_enough_open_markets(db_session: AsyncSession) -> None:
    settings = _settings(drift_min_expected_open_markets=2)
    await _create_market(db_session, "KXBTC-A", MarketStatus.OPEN)
    await _create_market(db_session, "KXBTC-B", MarketStatus.OPEN)
    await db_session.commit()

    service = DriftDetectionService(db_session, settings)
    assessment = await service.assess(NOW)
    frequency = next(s for s in assessment.signals if s.name == "MARKET_FREQUENCY")
    assert frequency.severity == DriftSeverity.NONE
