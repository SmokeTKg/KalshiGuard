from __future__ import annotations

from decimal import Decimal

from app.clients.binance_orderbook import LocalOrderBook
from app.features.orderbook_features import (
    OrderBookState,
    compute_depth,
    compute_imbalance,
    compute_liquidity_split,
    compute_microprice,
    compute_microprice_distance_bps,
    compute_spread_bps,
    compute_top_level_concentration,
)


def _book(bids: list[tuple[str, str]], asks: list[tuple[str, str]]) -> OrderBookState:
    return OrderBookState(
        bids=tuple((Decimal(p), Decimal(q)) for p, q in bids),
        asks=tuple((Decimal(p), Decimal(q)) for p, q in asks),
    )


def test_from_local_book_sorts_correctly() -> None:
    local = LocalOrderBook("BTCUSDT")
    local.load_snapshot(
        1,
        bids=[(Decimal("99"), Decimal("1")), (Decimal("100"), Decimal("2"))],
        asks=[(Decimal("102"), Decimal("1")), (Decimal("101"), Decimal("2"))],
    )
    state = OrderBookState.from_local_book(local)
    assert state.bids[0][0] == Decimal("100")  # mejor bid = precio más alto
    assert state.asks[0][0] == Decimal("101")  # mejor ask = precio más bajo


def test_spread_bps() -> None:
    book = _book([("100", "1")], [("101", "1")])
    # mid = 100.5, spread = 1 -> 1/100.5 * 10000 ≈ 99.50...
    result = compute_spread_bps(book)
    assert result is not None
    expected = (Decimal("1") / Decimal("100.5")) * Decimal(10_000)
    assert abs(result - expected) < Decimal("0.001")


def test_spread_bps_none_when_one_side_missing() -> None:
    book = _book([("100", "1")], [])
    assert compute_spread_bps(book) is None


def test_compute_depth_respects_max_levels() -> None:
    levels = ((Decimal("100"), Decimal("1")), (Decimal("99"), Decimal("2")))
    assert compute_depth(levels) == Decimal("3")
    assert compute_depth(levels, max_levels=1) == Decimal("1")


def test_imbalance_positive_when_more_bid_depth() -> None:
    book = _book([("100", "10")], [("101", "5")])
    result = compute_imbalance(book)
    assert result == Decimal("5") / Decimal("15")


def test_imbalance_none_when_book_empty() -> None:
    book = _book([], [])
    assert compute_imbalance(book) is None


def test_microprice_weighted_toward_smaller_side_price() -> None:
    # Más cantidad en el ask -> el microprecio se acerca al bid.
    book = _book([("100", "1")], [("102", "9")])
    result = compute_microprice(book)
    # (100*9 + 102*1) / 10 = 1002/10 = 100.2
    assert result == Decimal("100.2")


def test_microprice_distance_bps_matches_manual_calc() -> None:
    book = _book([("100", "1")], [("102", "9")])
    result = compute_microprice_distance_bps(book)
    assert result is not None
    mid = Decimal("101")
    microprice = Decimal("100.2")
    expected = ((microprice - mid) / mid) * Decimal(10_000)
    assert abs(result - expected) < Decimal("0.0001")


def test_top_level_concentration() -> None:
    levels = ((Decimal("100"), Decimal("8")), (Decimal("99"), Decimal("2")))
    result = compute_top_level_concentration(levels)
    assert result == Decimal("0.8")


def test_top_level_concentration_none_when_empty() -> None:
    assert compute_top_level_concentration(()) is None


def test_liquidity_split_near_and_far() -> None:
    mid = Decimal("100")
    levels = (
        (Decimal("99.99"), Decimal("1")),  # 10 bps de distancia
        (Decimal("95"), Decimal("2")),  # 500 bps de distancia
    )
    result = compute_liquidity_split(levels, mid, threshold_bps=Decimal("50"))
    assert result == (Decimal("1"), Decimal("2"))
