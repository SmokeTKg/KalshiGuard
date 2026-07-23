from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.clients.binance_orderbook import OrderBookSyncState
from app.config import Settings
from app.domain.enums import DataQualityEventType, DataQualityLevel
from app.services.data_quality_service import DataQualityService, QualityAssessmentInput

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _good_input(**overrides: object) -> QualityAssessmentInput:
    defaults: dict[str, object] = dict(
        now=NOW,
        kalshi_timestamp=NOW - timedelta(seconds=1),
        kalshi_yes_bid=Decimal("0.55"),
        kalshi_yes_ask=Decimal("0.57"),
        kalshi_depth=Decimal("200"),
        binance_timestamp=NOW - timedelta(seconds=1),
        binance_bid=Decimal("100.00"),
        binance_ask=Decimal("100.01"),
        binance_orderbook_state=OrderBookSyncState.SYNCHRONIZED,
    )
    defaults.update(overrides)
    return QualityAssessmentInput(**defaults)  # type: ignore[arg-type]


def test_all_good_data_is_good_quality() -> None:
    service = DataQualityService(_settings())
    result = service.assess(_good_input())
    assert result.level == DataQualityLevel.GOOD
    assert result.issues == []
    assert not result.blocks_signal


def test_missing_kalshi_data_is_insufficient() -> None:
    service = DataQualityService(_settings())
    result = service.assess(_good_input(kalshi_timestamp=None))
    assert result.level == DataQualityLevel.INSUFFICIENT
    assert result.blocks_signal
    assert any(
        i.event_type == DataQualityEventType.STALE_DATA and i.source == "kalshi"
        for i in result.issues
    )


def test_stale_binance_data_is_insufficient() -> None:
    service = DataQualityService(_settings(stale_binance_seconds=5))
    result = service.assess(_good_input(binance_timestamp=NOW - timedelta(seconds=30)))
    assert result.level == DataQualityLevel.INSUFFICIENT
    assert any(
        i.event_type == DataQualityEventType.STALE_DATA and i.source == "binance"
        for i in result.issues
    )


def test_crossed_kalshi_book_is_insufficient() -> None:
    service = DataQualityService(_settings())
    result = service.assess(
        _good_input(kalshi_yes_bid=Decimal("0.90"), kalshi_yes_ask=Decimal("0.10"))
    )
    assert result.level == DataQualityLevel.INSUFFICIENT
    assert any(i.event_type == DataQualityEventType.CROSSED_BOOK for i in result.issues)


def test_crossed_binance_book_is_insufficient() -> None:
    service = DataQualityService(_settings())
    result = service.assess(_good_input(binance_bid=Decimal("101"), binance_ask=Decimal("100")))
    assert result.level == DataQualityLevel.INSUFFICIENT
    assert any(
        i.event_type == DataQualityEventType.CROSSED_BOOK and i.source == "binance"
        for i in result.issues
    )


def test_low_depth_is_acceptable_not_insufficient() -> None:
    service = DataQualityService(_settings(min_market_depth=500))
    result = service.assess(_good_input(kalshi_depth=Decimal("10")))
    assert result.level == DataQualityLevel.ACCEPTABLE
    assert any(i.event_type == DataQualityEventType.INSUFFICIENT_DEPTH for i in result.issues)
    assert not result.blocks_signal


def test_wide_spread_is_acceptable() -> None:
    service = DataQualityService(_settings(max_market_spread=0.01))
    result = service.assess(
        _good_input(kalshi_yes_bid=Decimal("0.50"), kalshi_yes_ask=Decimal("0.60"))
    )
    assert result.level == DataQualityLevel.ACCEPTABLE
    assert any(i.event_type == DataQualityEventType.WIDE_SPREAD for i in result.issues)


def test_sequence_gap_is_insufficient() -> None:
    service = DataQualityService(_settings())
    result = service.assess(_good_input(binance_orderbook_state=OrderBookSyncState.GAP_DETECTED))
    assert result.level == DataQualityLevel.INSUFFICIENT
    assert any(i.event_type == DataQualityEventType.SEQUENCE_GAP for i in result.issues)


def test_awaiting_snapshot_is_also_insufficient() -> None:
    service = DataQualityService(_settings())
    result = service.assess(
        _good_input(binance_orderbook_state=OrderBookSyncState.AWAITING_SNAPSHOT)
    )
    assert result.level == DataQualityLevel.INSUFFICIENT


def test_temporal_misalignment_without_individual_staleness_is_acceptable() -> None:
    # Ambas fuentes están dentro de su propio umbral de antigüedad (nada de
    # STALE_DATA), pero muy desalineadas entre sí.
    service = DataQualityService(_settings(stale_kalshi_seconds=60, stale_binance_seconds=5))
    result = service.assess(
        _good_input(
            kalshi_timestamp=NOW - timedelta(seconds=50),
            binance_timestamp=NOW - timedelta(seconds=4),
        )
    )
    assert not any(i.event_type == DataQualityEventType.STALE_DATA for i in result.issues)
    assert any(i.event_type == DataQualityEventType.TEMPORAL_MISALIGNMENT for i in result.issues)
    assert result.level == DataQualityLevel.ACCEPTABLE
    assert not result.blocks_signal
