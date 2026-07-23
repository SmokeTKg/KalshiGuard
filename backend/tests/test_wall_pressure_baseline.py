from __future__ import annotations

from decimal import Decimal

from app.features.orderbook_features import OrderBookState
from app.features.wall_pressure_baseline import (
    compute_wall_persistence,
    compute_wall_pressure_score,
    find_largest_wall,
)


def _book(bids: list[tuple[str, str]], asks: list[tuple[str, str]]) -> OrderBookState:
    return OrderBookState(
        bids=tuple((Decimal(p), Decimal(q)) for p, q in bids),
        asks=tuple((Decimal(p), Decimal(q)) for p, q in asks),
    )


def test_find_largest_wall_picks_highest_relative_size() -> None:
    levels = (
        (Decimal("100"), Decimal("1")),
        (Decimal("99"), Decimal("50")),  # muy por encima del resto -> mayor z-score
        (Decimal("98"), Decimal("1")),
    )
    wall = find_largest_wall(levels, mid=Decimal("100"), side="BID")
    assert wall is not None
    assert wall.price == Decimal("99")
    assert wall.z_score > 0


def test_find_largest_wall_none_for_empty_levels() -> None:
    assert find_largest_wall((), mid=Decimal("100"), side="BID") is None


def test_flat_book_has_zero_pressure() -> None:
    book = _book([("99", "10"), ("98", "10")], [("101", "10"), ("102", "10")])
    assert compute_wall_pressure_score(book) == Decimal("0")


def test_large_close_bid_wall_gives_positive_pressure() -> None:
    book = _book(
        bids=[("99.99", "100"), ("99.98", "1"), ("99.97", "1")],
        asks=[("100.01", "1"), ("100.02", "1"), ("100.03", "1")],
    )
    score = compute_wall_pressure_score(book)
    assert score > Decimal("0")


def test_large_close_ask_wall_gives_negative_pressure() -> None:
    book = _book(
        bids=[("99.99", "1"), ("99.98", "1"), ("99.97", "1")],
        asks=[("100.01", "100"), ("100.02", "1"), ("100.03", "1")],
    )
    score = compute_wall_pressure_score(book)
    assert score < Decimal("0")


def test_wall_beyond_max_distance_is_ignored() -> None:
    book = _book(
        bids=[("50", "1000"), ("99.99", "1")],  # pared enorme pero muy lejos
        asks=[("100.01", "1")],
    )
    score = compute_wall_pressure_score(book, max_distance_bps=Decimal("10"))
    # La pared lejana (a ~5000 bps) se ignora; sin otra señal fuerte, el puntaje
    # queda cerca de cero.
    assert abs(score) < Decimal("0.1")


def test_score_is_clipped_to_unit_interval() -> None:
    book = _book(bids=[("99.999", "1000000")], asks=[("100.001", "1")])
    score = compute_wall_pressure_score(book)
    assert Decimal("-1") <= score <= Decimal("1")


def test_wall_persistence_full_when_same_price_every_snapshot() -> None:
    books = [_book([("99.99", "50"), ("99.98", "1")], [("100.01", "1")]) for _ in range(4)]
    result = compute_wall_persistence(books, side="BID")
    assert result == Decimal("1")


def test_wall_persistence_partial_when_wall_disappears() -> None:
    with_wall = _book([("99.99", "50"), ("99.98", "1")], [("100.01", "1")])
    without_wall = _book([("99.99", "1"), ("99.98", "1")], [("100.01", "1")])
    books = [with_wall, with_wall, without_wall, without_wall]
    result = compute_wall_persistence(books, side="BID")
    assert result == Decimal("0.5")


def test_wall_persistence_none_when_no_wall_ever_found() -> None:
    flat = _book([("99.99", "1"), ("99.98", "1")], [("100.01", "1"), ("100.02", "1")])
    result = compute_wall_persistence([flat, flat], side="BID")
    assert result is None


def test_wall_persistence_none_for_empty_series() -> None:
    assert compute_wall_persistence([], side="BID") is None
