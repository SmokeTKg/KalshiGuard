"""Diagnóstico del historial de decisiones (sección 13 del requerimiento de
arquitectura del motor de decisiones): conteos concretos para investigar por
qué el historial mostraba miles de filas FALTAN DATOS con cobertura 0 %.

Solo lectura: no borra ni modifica ninguna fila.

Uso:
    cd backend
    ./.venv/Scripts/python -m scripts.diagnostico_historial
"""

from __future__ import annotations

import asyncio
from collections import Counter

from sqlalchemy import func, select

from app.domain.enums import OperationalOutcome
from app.models.base import get_session_factory
from app.models.decision_record import DecisionRecord
from app.repositories.model_registry_repository import ModelRegistryRepository


async def main() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        total = (
            await session.execute(select(func.count()).select_from(DecisionRecord))
        ).scalar_one()

        outcome_rows = (
            await session.execute(
                select(DecisionRecord.outcome, func.count())
                .group_by(DecisionRecord.outcome)
            )
        ).all()
        outcome_counts = {outcome.value: count for outcome, count in outcome_rows}

        quality_rows = (
            await session.execute(
                select(DecisionRecord.data_quality, func.count())
                .group_by(DecisionRecord.data_quality)
            )
        ).all()
        quality_counts = {quality.value: count for quality, count in quality_rows}

        resolved_count = (
            await session.execute(
                select(func.count())
                .select_from(DecisionRecord)
                .where(DecisionRecord.resolved.is_(True))
            )
        ).scalar_one()

        trainable_count = (
            await session.execute(
                select(func.count())
                .select_from(DecisionRecord)
                .where(
                    DecisionRecord.resolved.is_(True),
                    DecisionRecord.probability_estimated.is_not(None),
                )
            )
        ).scalar_one()

        missing_data_reasons = (
            await session.execute(
                select(DecisionRecord.reasons).where(
                    DecisionRecord.outcome == OperationalOutcome.MISSING_DATA
                )
            )
        ).scalars().all()
        reason_counter: Counter[str] = Counter()
        for reasons in missing_data_reasons:
            for reason in reasons or []:
                reason_counter[reason] += 1

        model_version_rows = (
            await session.execute(
                select(DecisionRecord.model_version, func.count())
                .group_by(DecisionRecord.model_version)
            )
        ).all()

        champion = await ModelRegistryRepository(session).get_champion()

        print("=== DIAGNÓSTICO DEL HISTORIAL DE DECISIONES ===")
        print(f"Evaluaciones totales:              {total}")
        print()
        print("Por resultado:")
        for outcome in OperationalOutcome:
            print(f"  {outcome.value:20s} {outcome_counts.get(outcome.value, 0)}")
        print()
        print("Por calidad de datos:")
        for level, count in sorted(quality_counts.items()):
            print(f"  {level:20s} {count}")
        print()
        print(f"Mercados resueltos (resolved=True): {resolved_count}")
        print(
            f"Ejemplos disponibles para calibración (resueltos con probabilidad): {trainable_count}"
        )
        print()
        print("Motivos exactos de FALTAN DATOS (conteo de apariciones):")
        if reason_counter:
            for reason, count in reason_counter.most_common():
                print(f"  {reason:30s} {count}")
        else:
            print("  (no hay filas FALTAN DATOS)")
        print()
        print("Distribución de model_version (None = sin ninguna probabilidad disponible):")
        for version, count in sorted(model_version_rows, key=lambda row: (row[0] or "")):
            print(f"  {version!r:30s} {count}")
        print()
        print(f"Modelo campeón vigente: {champion.version if champion else 'NINGUNO'}")


if __name__ == "__main__":
    asyncio.run(main())
