"""Endpoints de salud, disponibilidad y estado del sistema (secciones 33 y 42)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import get_session

router = APIRouter(tags=["salud"])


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
async def system_status() -> dict[str, object]:
    """Estado comprensible del sistema, sin infraestructura ni secretos (sección 37)."""

    return {
        "kalshi_conectado": False,
        "binance_conectado": False,
        "datos_actualizados": False,
        "modelo": "VALIDACIÓN EN CURSO",
        "ultima_actualizacion": None,
        "nota": "Fase 1: ingesta real todavía no implementada.",
    }
