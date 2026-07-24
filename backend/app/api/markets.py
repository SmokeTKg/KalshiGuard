"""Endpoints de mercados (sección 33): `GET /markets`, `/markets/{id}`,
`/markets/{id}/presentation`. Todos son de solo lectura; ninguno acepta
verbos de escritura."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.ml.champion_model import load_champion_model
from app.models.base import get_session
from app.presentation.decision_presentation_service import PresentationInput, build_presentation
from app.presentation.spanish_dictionary import MESSAGES
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.decision_engine import Decision
from app.services.decision_orchestrator import DecisionOrchestrator

router = APIRouter(tags=["mercados"])


@router.get("/markets")
async def list_markets(
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    markets = await MarketRepository(session).list_open_compatible()
    if not markets:
        return {
            "mercados": [],
            "mensaje": MESSAGES["no_compatible_markets"],
            "explicacion": MESSAGES["no_compatible_markets_explainer"],
        }
    return {
        "mercados": [
            {
                "id": str(market.external_ticker),
                "pregunta": market.title,
            }
            for market in markets
        ]
    }


async def _get_market_or_404(session: AsyncSession, market_id: str) -> Any:
    market = await MarketRepository(session).get_by_ticker(market_id)
    if market is None:
        raise HTTPException(status_code=404, detail="No se encontró el mercado solicitado.")
    return market


@router.get("/markets/{market_id}")
async def get_market(
    market_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    market = await _get_market_or_404(session, market_id)
    return {
        "id": market.external_ticker,
        "pregunta": market.title,
        "subtitulo": market.subtitle,
    }


@router.get("/markets/{market_id}/presentation")
async def get_market_presentation(
    market_id: str,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    market = await _get_market_or_404(session, market_id)

    decision_repo = DecisionRecordRepository(session)
    record = await decision_repo.latest_for_market(market.id)

    now = datetime.now(UTC)
    if record is None:
        # Todavía no hay ninguna decisión calculada para este mercado; se
        # calcula una en el momento en vez de mostrar un estado vacío
        # engañoso (sección 4.4: la abstención es un resultado válido, pero
        # "no hay datos todavía" es distinto de "no conviene operar"). Usa el
        # modelo campeón si existe (con reserva automática al motor inicial),
        # igual que el ciclo programado — nunca solo el motor inicial por
        # defecto en este camino específico.
        model = await load_champion_model(
            session, model_directory=settings.model_directory, settings=settings
        )
        orchestrator = DecisionOrchestrator(session, settings, model=model)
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

    champion = await ModelRegistryRepository(session).get_champion()
    presentation_input = PresentationInput(
        market_id=market.external_ticker,
        question=market.title,
        market_status=market.status,
        close_time=market.close_time,
        time_remaining_seconds=record.time_remaining_seconds,
        decision=decision,
        updated_at=record.timestamp_decision,
        incompatibility_reason=market.incompatibility_reason,
        decision_origin=record.decision_origin,
        has_champion_model=champion is not None,
    )
    return build_presentation(presentation_input)
