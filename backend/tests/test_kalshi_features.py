from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.features.bitcoin_price_features import compute_return
from app.features.kalshi_features import (
    compute_distance_to_extremes,
    compute_single_level_depth,
    compute_spread,
    compute_time_remaining_seconds,
    compute_yes_no_consistency_gap,
    no_mid_price,
    snapshots_to_price_points,
    yes_mid_price,
)
from app.models.market_snapshot import MarketSnapshot

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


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
        yes_ask_size=Decimal("150"),
        last_price=Decimal("0.57"),
        volume=Decimal("1000"),
        open_interest=Decimal("500"),
        spread=Decimal("0.05"),
        depth=Decimal("250"),
        content_hash="x",
    )
    defaults.update(overrides)
    return MarketSnapshot(**defaults)  # type: ignore[arg-type]


def test_yes_and_no_mid_price() -> None:
    snapshot = _snapshot()
    assert yes_mid_price(snapshot) == Decimal("0.575")
    assert no_mid_price(snapshot) == Decimal("0.425")


def test_spread_and_depth() -> None:
    snapshot = _snapshot()
    assert compute_spread(snapshot) == Decimal("0.05")
    assert compute_single_level_depth(snapshot) == Decimal("250")


def test_consistency_gap_zero_for_perfectly_complementary_market() -> None:
    snapshot = _snapshot(
        yes_bid=Decimal("0.50"),
        yes_ask=Decimal("0.50"),
        no_bid=Decimal("0.50"),
        no_ask=Decimal("0.50"),
    )
    assert compute_yes_no_consistency_gap(snapshot) == Decimal("0")


def test_consistency_gap_nonzero_when_sides_disagree() -> None:
    # mid(YES)=0.575, mid(NO)=0.425 -> suman 1.0 exactamente en este fixture base
    snapshot = _snapshot()
    assert compute_yes_no_consistency_gap(snapshot) == Decimal("0")

    skewed = _snapshot(no_bid=Decimal("0.50"), no_ask=Decimal("0.55"))
    # mid(YES)=0.575, mid(NO)=0.525 -> suma 1.10 -> gap 0.10
    assert compute_yes_no_consistency_gap(skewed) == Decimal("0.10")


def test_distance_to_extremes() -> None:
    snapshot = _snapshot(yes_bid=Decimal("0.90"), yes_ask=Decimal("0.94"))
    # mid = 0.92 -> distancia al extremo más cercano (1) = 0.08
    result = compute_distance_to_extremes(snapshot)
    assert result == Decimal("0.08")


def test_time_remaining_seconds() -> None:
    close_time = T0 + timedelta(minutes=10)
    assert compute_time_remaining_seconds(close_time, T0) == 600


def test_time_remaining_seconds_never_negative() -> None:
    close_time = T0 - timedelta(minutes=5)
    assert compute_time_remaining_seconds(close_time, T0) == 0


def test_time_remaining_seconds_none_when_no_close_time() -> None:
    assert compute_time_remaining_seconds(None, T0) is None


def test_snapshots_to_price_points_reuses_bitcoin_return_math() -> None:
    early = _snapshot(provider_timestamp=T0, yes_bid=Decimal("0.50"), yes_ask=Decimal("0.50"))
    later = _snapshot(
        provider_timestamp=T0 + timedelta(seconds=60),
        yes_bid=Decimal("0.55"),
        yes_ask=Decimal("0.55"),
    )
    points = snapshots_to_price_points([later, early])  # orden invertido a propósito
    assert points[0].timestamp == T0

    result = compute_return(points, T0 + timedelta(seconds=60), window_seconds=60)
    assert result == Decimal("0.10")  # (0.55-0.50)/0.50
