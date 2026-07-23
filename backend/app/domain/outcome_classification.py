"""Clasifica un `DecisionRecord` frente a su resultado oficial (sección 38).

Función pura: no toca la base de datos ni el reloj. Compara `favored_side`
(SÍ/NO, el lado del contrato de Kalshi que la decisión favoreció) contra
`official_outcome` (SÍ/NO, el resultado oficial de Kalshi) — nunca
`direction` (SUBE/BAJA), porque Kalshi liquida en términos de SÍ/NO, no de
dirección de precio.
"""

from __future__ import annotations

from app.domain.enums import FavoredSide, OperationalOutcome, ResolutionStatus

_DIRECTIONAL_OUTCOMES = frozenset({OperationalOutcome.UP, OperationalOutcome.DOWN})


def classify_resolution(
    *,
    outcome: OperationalOutcome,
    favored_side: FavoredSide | None,
    official_outcome: FavoredSide | None,
) -> ResolutionStatus:
    if official_outcome is None:
        return ResolutionStatus.PENDING
    if outcome not in _DIRECTIONAL_OUTCOMES or favored_side is None:
        return ResolutionStatus.ABSTENTION
    return ResolutionStatus.HIT if favored_side == official_outcome else ResolutionStatus.MISS
