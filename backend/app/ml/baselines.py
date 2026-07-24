"""Referencias mínimas (sección 21.1) contra las que se compara cualquier
modelo entrenado, sección 23: "Comparación con probabilidad del mercado" y
"Comparación con baseline conceptual". Funciones puras sobre
`TrainingExample` — nunca acceden a la base de datos ni a un modelo."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.ml.dataset import TrainingExample


def market_implied_probability(example: TrainingExample) -> float | None:
    """La probabilidad que el propio mercado de Kalshi ya implica (punto
    medio SÍ/NO) en el instante de la decisión — el baseline más simple
    posible: "confía en el precio que el mercado ya te está mostrando"."""

    return example.market_probability


def initial_engine_probability(example: TrainingExample) -> float | None:
    """La probabilidad del motor operativo inicial determinista
    (`app/services/initial_engine.py`) para este mismo ejemplo —
    `base_exceedance_probability` ya viaja en `TRAINABLE_FEATURE_KEYS`
    (fase 5), así que no hace falta recalcular nada aquí. Un modelo
    candidato solo puede convertirse en campeón si mejora esta referencia
    fuera de muestra (sección 8: "compara contra el motor inicial"), no
    solo el precio de mercado."""

    return example.features.get("base_exceedance_probability")


@dataclass(frozen=True)
class HistoricalFrequencyBaseline:
    """Frecuencia histórica de `y_evento=SÍ` por segmento (sección 21.1),
    ajustada únicamamente sobre la ventana de entrenamiento de cada pliegue
    walk-forward — nunca sobre datos de calibración o evaluación, para no
    filtrar información del futuro (sección 20.4)."""

    segment_fn: Callable[[TrainingExample], str]
    frequencies: dict[str, float]
    overall_frequency: float

    def predict(self, example: TrainingExample) -> float:
        segment = self.segment_fn(example)
        return self.frequencies.get(segment, self.overall_frequency)

    @classmethod
    def fit(
        cls, train_examples: list[TrainingExample], segment_fn: Callable[[TrainingExample], str]
    ) -> HistoricalFrequencyBaseline:
        if not train_examples:
            return cls(segment_fn=segment_fn, frequencies={}, overall_frequency=0.5)

        overall = sum(1 for e in train_examples if e.label_yes) / len(train_examples)

        buckets: dict[str, list[bool]] = {}
        for example in train_examples:
            buckets.setdefault(segment_fn(example), []).append(example.label_yes)

        frequencies = {
            segment: sum(labels) / len(labels) for segment, labels in buckets.items()
        }
        return cls(segment_fn=segment_fn, frequencies=frequencies, overall_frequency=overall)


def segment_by_event_type(example: TrainingExample) -> str:
    return example.event_type.value


def segment_by_horizon_bucket(example: TrainingExample) -> str:
    hours = example.horizon_seconds / 3600
    if hours <= 1:
        return "<=1h"
    if hours <= 6:
        return "1-6h"
    if hours <= 24:
        return "6-24h"
    return ">24h"
