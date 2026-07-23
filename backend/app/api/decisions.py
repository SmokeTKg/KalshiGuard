"""Endpoints de decisiones (sección 33 y 38): `GET /decisions/latest`,
`GET /decisions/history`.

La selección automática de mercado aquí es deliberadamente simple (el primer
mercado abierto y compatible encontrado) — no implementa todavía la
priorización completa de la sección 53 (liquidez, diferencial, tiempo
restante). Se documenta como una simplificación conocida, no como el
algoritmo final.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.models.base import get_session
from app.models.market import Market
from app.presentation.decision_presentation_service import PresentationInput, build_presentation
from app.presentation.spanish_dictionary import MESSAGES, outcome_text
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository
from app.services.decision_engine import Decision
from app.services.decision_orchestrator import DecisionOrchestrator

router = APIRouter(tags=["decisiones"])


async def _select_default_market(session: AsyncSession) -> Market | None:
    markets = await MarketRepository(session).list_open_compatible()
    return markets[0] if markets else None


async def _resolve_market(session: AsyncSession, market_id: str | None) -> Market | None:
    if market_id:
        return await MarketRepository(session).get_by_ticker(market_id)
    return await _select_default_market(session)


@router.get("/decisions/latest")
async def get_latest_decision(
    market_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    market = await _resolve_market(session, market_id)
    if market is None:
        return {
            "mensaje": MESSAGES["no_compatible_markets"],
            "explicacion": MESSAGES["no_compatible_markets_explainer"],
        }

    decision_repo = DecisionRecordRepository(session)
    record = await decision_repo.latest_for_market(market.id)

    now = datetime.now(UTC)
    if record is None:
        orchestrator = DecisionOrchestrator(session, settings)
        result = await orchestrator.run_for_market(market, as_of=now)
        await session.commit()
        record = result.record

    decision = Decision(
        outcome=record.outcome,
        quality=record.data_quality,
        risk=record.risk,
        reasons=tuple(record.reasons),
        direction=record.direction,
        favored_side=record.favored_side,
        probability_estimated=record.probability_estimated,
        probability_market=record.probability_market,
        interval_lower=record.interval_lower,
        interval_upper=record.interval_upper,
        edge_points=record.edge_points,
        model_version=record.model_version,
    )
    presentation_input = PresentationInput(
        market_id=market.external_ticker,
        question=market.title,
        market_status=market.status,
        close_time=market.close_time,
        time_remaining_seconds=record.time_remaining_seconds,
        decision=decision,
        updated_at=record.timestamp_decision,
        incompatibility_reason=market.incompatibility_reason,
    )
    return build_presentation(presentation_input)


@router.get("/decisions/history")
async def get_decision_history(
    market_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    market = await _resolve_market(session, market_id)
    if market is None:
        return {
            "decisiones": [],
            "mensaje": MESSAGES["no_compatible_markets"],
        }

    records = await DecisionRecordRepository(session).history_for_market(market.id, limit=limit)
    return {
        "decisiones": [
            {
                "fecha": record.timestamp_decision.isoformat(),
                "codigo": outcome_text(record.outcome),
                "probabilidad_estimada_porcentaje": (
                    int(record.probability_estimated * 100)
                    if record.probability_estimated is not None
                    else None
                ),
                "probabilidad_mercado_porcentaje": (
                    int(record.probability_market * 100)
                    if record.probability_market is not None
                    else None
                ),
                "resuelta": record.resolved,
                "resultado_oficial": record.official_outcome,
            }
            for record in records
        ]
    }
