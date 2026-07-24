"""Endpoints de decisiones (sección 33 y 38): `GET /decisions/latest`,
`GET /decisions/history`, `GET /decisions/metrics`.

La selección automática de mercado en `/decisions/latest` es deliberadamente
simple (el primer mercado abierto y compatible encontrado) — no implementa
todavía la priorización completa de la sección 53 (liquidez, diferencial,
tiempo restante). Se documenta como una simplificación conocida, no como el
algoritmo final.

`/decisions/history` y `/decisions/metrics` cubren todos los mercados por
defecto (sección 38: una página de historial, no una vista por mercado), con
`market_id` como uno más de varios filtros opcionales, no como el eje
principal de navegación.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.domain.enums import ResolutionStatus
from app.ml.champion_model import load_champion_model
from app.models.base import get_session
from app.models.decision_record import DecisionRecord
from app.models.market import Market
from app.presentation.decision_presentation_service import PresentationInput, build_presentation
from app.presentation.spanish_dictionary import (
    MESSAGES,
    decision_origin_text,
    model_version_text,
    outcome_text,
    resolution_status_text,
)
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.decision_engine import Decision
from app.services.decision_orchestrator import DecisionOrchestrator
from app.services.drift_detection_service import DriftDetectionService
from app.services.evaluation_metrics_service import EvaluationMetricsService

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
        model = await load_champion_model(
            session, model_directory=settings.model_directory, settings=settings
        )
        drift = await DriftDetectionService(session, settings).assess(now)
        orchestrator = DecisionOrchestrator(
            session, settings, model=model, drift_severity=drift.overall_severity
        )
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


_ESTADO_QUERY_TO_RESOLUTION_STATUS = {
    "PENDIENTE": ResolutionStatus.PENDING,
    "ACERTADA": ResolutionStatus.HIT,
    "INCORRECTA": ResolutionStatus.MISS,
    "ABSTENCION": ResolutionStatus.ABSTENTION,
}


def _history_item(record: DecisionRecord, market: Market) -> dict[str, Any]:
    return {
        "fecha": record.timestamp_decision.isoformat(),
        "mercado": {"id": market.external_ticker, "pregunta": market.title},
        "codigo": outcome_text(record.outcome),
        "probabilidad_estimada_porcentaje": (
            int(record.probability_estimated * 100)
            if record.probability_estimated is not None
            else None
        ),
        "probabilidad_mercado_porcentaje": (
            int(record.probability_market * 100) if record.probability_market is not None else None
        ),
        "resultado_oficial": record.official_outcome,
        "estado": resolution_status_text(record.resolution_status),
        "modelo": model_version_text(record.model_version),
        "motor_origen": decision_origin_text(record.decision_origin),
        "operable": record.operable,
    }


@router.get("/decisions/history")
async def get_decision_history(
    market_id: str | None = Query(default=None),
    estado: str | None = Query(
        default=None, description="PENDIENTE|ACERTADA|INCORRECTA|ABSTENCION"
    ),
    desde: datetime | None = Query(default=None),
    hasta: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    resolution_status = None
    if estado is not None:
        resolution_status = _ESTADO_QUERY_TO_RESOLUTION_STATUS.get(estado.upper())

    rows = await DecisionRecordRepository(session).list_history(
        market_ticker=market_id,
        resolution_status=resolution_status,
        since=desde,
        until=hasta,
        limit=limit,
        offset=offset,
    )
    return {"decisiones": [_history_item(record, market) for record, market in rows]}


@router.get("/decisions/metrics")
async def get_evaluation_metrics(
    market_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Métricas de evaluación (sección 14.13 y 38): siempre acompañadas del
    tamaño de muestra, nunca mostradas solas."""

    market = await MarketRepository(session).get_by_ticker(market_id) if market_id else None
    if market_id and market is None:
        return {"tamano_muestra": 0, "mensaje": MESSAGES["no_compatible_markets"]}

    decision_repo = DecisionRecordRepository(session)
    if market is not None:
        records = await decision_repo.history_for_market(market.id, limit=5000)
    else:
        rows = await decision_repo.list_history(limit=5000)
        records = [record for record, _ in rows]

    metrics = EvaluationMetricsService().compute(records)

    def _pct(value: Decimal | None) -> int | None:
        return int(value * 100) if value is not None else None

    return {
        "tamano_muestra": metrics.sample_size,
        "conteos": {
            "acertadas": metrics.hit_count,
            "incorrectas": metrics.miss_count,
            "abstenciones": metrics.abstention_count,
        },
        "precision_senales_porcentaje": _pct(metrics.hit_rate),
        "tasa_abstencion_porcentaje": _pct(metrics.abstention_rate),
        "cobertura_porcentaje": _pct(metrics.coverage),
        "calibracion": {
            "tamano_muestra": metrics.probability_sample_size,
            "brier_score": float(metrics.brier_score) if metrics.brier_score is not None else None,
            "perdida_logaritmica": float(metrics.log_loss)
            if metrics.log_loss is not None
            else None,
            "error_calibracion": (
                float(metrics.calibration_error) if metrics.calibration_error is not None else None
            ),
        },
    }
