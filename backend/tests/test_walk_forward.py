from __future__ import annotations

import pytest

from app.ml.walk_forward import make_walk_forward_folds


def test_single_fold_when_exactly_one_window_fits() -> None:
    examples = list(range(10))
    folds = make_walk_forward_folds(examples, train_size=5, calibration_size=2, evaluation_size=3)
    assert len(folds) == 1
    assert folds[0].train == [0, 1, 2, 3, 4]
    assert folds[0].calibration == [5, 6]
    assert folds[0].evaluation == [7, 8, 9]


def test_advances_by_evaluation_size_by_default_with_no_overlap_in_evaluation() -> None:
    examples = list(range(20))
    folds = make_walk_forward_folds(examples, train_size=5, calibration_size=2, evaluation_size=3)
    assert len(folds) == 4
    assert folds[0].evaluation == [7, 8, 9]
    assert folds[1].train == [3, 4, 5, 6, 7]
    assert folds[1].calibration == [8, 9]
    assert folds[1].evaluation == [10, 11, 12]
    # Las ventanas de evaluación de pliegues sucesivos nunca se solapan.
    all_evaluations = [tuple(f.evaluation) for f in folds]
    assert len(all_evaluations) == len(set(all_evaluations))
    flattened = [i for f in folds for i in f.evaluation]
    assert len(flattened) == len(set(flattened))


def test_no_two_windows_within_a_fold_overlap() -> None:
    examples = list(range(10))
    folds = make_walk_forward_folds(examples, train_size=5, calibration_size=2, evaluation_size=3)
    fold = folds[0]
    assert set(fold.train).isdisjoint(fold.calibration)
    assert set(fold.calibration).isdisjoint(fold.evaluation)
    assert set(fold.train).isdisjoint(fold.evaluation)


def test_train_and_calibration_always_precede_evaluation_in_time() -> None:
    examples = list(range(30))
    folds = make_walk_forward_folds(examples, train_size=5, calibration_size=2, evaluation_size=3)
    for fold in folds:
        assert max(fold.train) < min(fold.calibration)
        assert max(fold.calibration) < min(fold.evaluation)


def test_empty_when_not_enough_examples_for_a_single_fold() -> None:
    examples = list(range(5))
    folds = make_walk_forward_folds(examples, train_size=5, calibration_size=2, evaluation_size=3)
    assert folds == []


def test_custom_step_can_overlap_evaluation_windows() -> None:
    examples = list(range(15))
    folds = make_walk_forward_folds(
        examples, train_size=5, calibration_size=2, evaluation_size=3, step=1
    )
    assert len(folds) == 6
    assert folds[1].train == [1, 2, 3, 4, 5]


def test_rejects_non_positive_window_sizes() -> None:
    with pytest.raises(ValueError):
        make_walk_forward_folds([1, 2, 3], train_size=0, calibration_size=1, evaluation_size=1)
