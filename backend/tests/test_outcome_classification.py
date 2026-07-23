from __future__ import annotations

from app.domain.enums import FavoredSide, OperationalOutcome, ResolutionStatus
from app.domain.outcome_classification import classify_resolution


def test_pending_when_no_official_outcome_yet() -> None:
    result = classify_resolution(
        outcome=OperationalOutcome.UP, favored_side=FavoredSide.YES, official_outcome=None
    )
    assert result is ResolutionStatus.PENDING


def test_hit_when_favored_side_matches_official_outcome() -> None:
    result = classify_resolution(
        outcome=OperationalOutcome.UP,
        favored_side=FavoredSide.YES,
        official_outcome=FavoredSide.YES,
    )
    assert result is ResolutionStatus.HIT


def test_miss_when_favored_side_does_not_match_official_outcome() -> None:
    result = classify_resolution(
        outcome=OperationalOutcome.DOWN,
        favored_side=FavoredSide.NO,
        official_outcome=FavoredSide.YES,
    )
    assert result is ResolutionStatus.MISS


def test_abstention_when_outcome_is_not_directional() -> None:
    for outcome in (
        OperationalOutcome.NO_TRADE,
        OperationalOutcome.MISSING_DATA,
        OperationalOutcome.INCOMPATIBLE_MARKET,
        OperationalOutcome.VALIDATING,
    ):
        result = classify_resolution(
            outcome=outcome, favored_side=None, official_outcome=FavoredSide.YES
        )
        assert result is ResolutionStatus.ABSTENTION


def test_abstention_when_directional_outcome_has_no_favored_side() -> None:
    # No debería ocurrir en la práctica (DecisionEngine siempre adjunta un lado
    # a UP/DOWN), pero la función no debe asumirlo y lanzar una excepción.
    result = classify_resolution(
        outcome=OperationalOutcome.UP, favored_side=None, official_outcome=FavoredSide.YES
    )
    assert result is ResolutionStatus.ABSTENTION
