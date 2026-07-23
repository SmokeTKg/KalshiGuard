from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from app.config import Settings
from app.models.market_snapshot import MarketSnapshot
from app.services.market_probability_service import MarketProbabilityService, compute_edge

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _snapshot(**overrides: object) -> MarketSnapshot:
    defaults: dict[str, object] = dict(
        market_id=1,
        provider_timestamp=T0,
        received_timestamp=T0,
        yes_bid=Decimal("0.55"),
        yes_ask=Decimal("0.60"),
        no_bid=Decimal("0.40"),
        no_ask=Decimal("0.45"),
        yes_bid_size=Decimal("100"),
        yes_ask_size=Decimal("100"),
        last_price=Decimal("0.57"),
        volume=Decimal("1000"),
        open_interest=Decimal("500"),
        spread=Decimal("0.05"),
        depth=Decimal("200"),
        content_hash="x",
    )
    defaults.update(overrides)
    return MarketSnapshot(**defaults)  # type: ignore[arg-type]


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def test_no_snapshot_is_unavailable() -> None:
    service = MarketProbabilityService(_settings())
    result = service.assess(None)
    assert result.available is False
    assert result.reliable is False
    assert "NO_KALSHI_DATA" in result.warnings


def test_reliable_snapshot_uses_mid_price_and_ask_as_cost() -> None:
    service = MarketProbabilityService(_settings(min_market_depth=50, max_market_spread=0.10))
    result = service.assess(_snapshot())

    assert result.available is True
    assert result.reliable is True
    assert result.probability_yes == Decimal("0.575")
    assert result.probability_no == Decimal("0.425")
    assert result.effective_cost_yes == Decimal("0.60")
    assert result.effective_cost_no == Decimal("0.45")
    assert result.warnings == ()


def test_low_depth_marks_unreliable() -> None:
    service = MarketProbabilityService(_settings(min_market_depth=500))
    result = service.assess(_snapshot())
    assert result.reliable is False
    assert "LOW_DEPTH" in result.warnings


def test_wide_spread_marks_unreliable() -> None:
    service = MarketProbabilityService(_settings(max_market_spread=0.01))
    result = service.assess(_snapshot())
    assert result.reliable is False
    assert "WIDE_SPREAD" in result.warnings


def test_compute_edge_formula() -> None:
    result = compute_edge(
        model_probability=Decimal("0.70"),
        effective_cost=Decimal("0.60"),
        uncertainty_margin=Decimal("0.05"),
    )
    assert result == Decimal("0.05")  # 0.70 - 0.60 - 0.05
