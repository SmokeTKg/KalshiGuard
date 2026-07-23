"""Validación temporal walk-forward (sección 23): entrenar con un período,
calibrar con el siguiente, evaluar con el que sigue a ese, avanzar la ventana
y repetir. Nunca evalúa sobre un ejemplo cuyo `decision_time` sea anterior o
igual al del conjunto de entrenamiento/calibración correspondiente — la
ordenación temporal estricta es la barrera contra fuga de la sección 20.4
aplicada a nivel de conjunto de datos completo, no solo de una variable.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WalkForwardFold[T]:
    train: list[T]
    calibration: list[T]
    evaluation: list[T]


def make_walk_forward_folds[T](
    examples_sorted_by_time: list[T],
    *,
    train_size: int,
    calibration_size: int,
    evaluation_size: int,
    step: int | None = None,
) -> list[WalkForwardFold[T]]:
    """`examples_sorted_by_time` debe venir ya ordenado por `decision_time`
    ascendente (lo garantiza `DatasetBuilder.build`). Cada pliegue usa una
    ventana contigua de `train_size` ejemplos para entrenar, los siguientes
    `calibration_size` para calibrar, y los `evaluation_size` posteriores a
    esos para evaluar — nunca solapados y siempre en ese orden temporal. La
    ventana avanza `step` ejemplos (por defecto, el tamaño de evaluación, para
    que los períodos de evaluación de pliegues sucesivos no se solapen)."""

    if train_size <= 0 or calibration_size <= 0 or evaluation_size <= 0:
        raise ValueError("Los tamaños de ventana deben ser positivos.")

    step = step or evaluation_size
    fold_size = train_size + calibration_size + evaluation_size

    folds: list[WalkForwardFold[T]] = []
    start = 0
    while start + fold_size <= len(examples_sorted_by_time):
        train_end = start + train_size
        calibration_end = train_end + calibration_size
        train = examples_sorted_by_time[start:train_end]
        calibration = examples_sorted_by_time[train_end:calibration_end]
        evaluation = examples_sorted_by_time[calibration_end : start + fold_size]
        folds.append(WalkForwardFold(train=train, calibration=calibration, evaluation=evaluation))
        start += step

    return folds
