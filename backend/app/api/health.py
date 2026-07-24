"""Endpoints de salud, disponibilidad y estado del sistema (secciones 33 y 42)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.models.base import get_session
from app.presentation.spanish_dictionary import drift_severity_text
from app.repositories.binance_repository import BinanceRepository
from app.repositories.market_snapshot_repository import MarketSnapshotRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.decision_orchestrator import DEFAULT_SYMBOL
from app.services.drift_detection_service import DriftDetectionService

_MODEL_VALIDATING_TEXT = "VALIDACIÓN EN CURSO"

router = APIRouter(tags=["salud"])

# Ventana de tolerancia para considerar una fuente "conectada": más generosa
# que el umbral de frescura de `DataQualityService` porque aquí se pregunta
# "¿el sondeo periódico sigue funcionando?", no "¿este dato concreto es lo
# bastante fresco para decidir?".
_CONEXION_MARGEN = 3


@router.get("/health")
async def health() -> dict[str, str]:
    return {"estado": "ok", "marca_temporal": datetime.now(UTC).isoformat()}


@router.get("/readiness")
async def readiness(session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    try:
        await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "estado": "listo" if db_ok else "no_listo",
        "base_de_datos": db_ok,
        "marca_temporal": datetime.now(UTC).isoformat(),
    }


@router.get("/system/status")
async def system_status(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Estado comprensible del sistema, sin infraestructura ni secretos (sección 37)."""

    now = datetime.now(UTC)

    latest_kalshi = await MarketSnapshotRepository(session).latest_received_timestamp()
    latest_tick = await BinanceRepository(session).latest_tick(symbol=DEFAULT_SYMBOL)
    latest_binance = latest_tick.received_timestamp if latest_tick else None

    kalshi_conectado = (
        latest_kalshi is not None
        and (now - latest_kalshi).total_seconds()
        <= settings.market_refresh_seconds * _CONEXION_MARGEN
    )
    binance_conectado = (
        latest_binance is not None
        and (now - latest_binance).total_seconds()
        <= settings.binance_tick_seconds * _CONEXION_MARGEN
    )

    marcas = [marca for marca in (latest_kalshi, latest_binance) if marca is not None]
    ultima_actualizacion = max(marcas) if marcas else None

    drift = await DriftDetectionService(session, settings).assess(now)

    return {
        "kalshi_conectado": kalshi_conectado,
        "binance_conectado": binance_conectado,
        "datos_actualizados": kalshi_conectado and binance_conectado,
        "modelo": await _model_status_text(session),
        "deriva": drift_severity_text(drift.overall_severity),
        "ultima_actualizacion": ultima_actualizacion.isoformat() if ultima_actualizacion else None,
        # Los minutos de cada hora en los que se recalcula la señal. El
        # frontend los usa para el contador de la próxima evaluación, sin
        # duplicar el valor de la configuración del backend.
        "evaluacion_minutos": settings.decision_schedule_minutes_list,
    }


async def _model_status_text(session: AsyncSession) -> str:
    """Sección 37: "Modelo aprobado o en validación" — nunca expone la
    versión interna ni hiperparámetros, solo si hay un campeón vigente."""

    champion = await ModelRegistryRepository(session).get_champion()
    return "MODELO APROBADO" if champion is not None else _MODEL_VALIDATING_TEXT
