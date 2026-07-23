"""`GET /bitcoin/resumen` (fase 11, mejora de interfaz): expone al frontend
los datos de Bitcoin que la ingesta ya persiste (fase 4) — último precio,
variación de 24 horas y una serie reciente de precios para graficar.

Solo lectura sobre la base de datos local: NO hace ninguna llamada a Binance
(la ingesta periódica ya lo hace); el frontend nunca habla con proveedores
externos directamente (sección 4.1). Cada campo es `None` honestamente cuando
el dato real todavía no existe — por ejemplo, la variación de 24 horas
requiere ~24 horas de velas acumuladas y no se aproxima con menos historial.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import get_session
from app.repositories.binance_repository import BinanceRepository
from app.services.decision_orchestrator import DEFAULT_SYMBOL

router = APIRouter(tags=["bitcoin"])

# La variación "de 24 horas" exige una vela cuyo inicio esté razonablemente
# cerca de hace 24 horas. Con velas de 1 minuto acumulándose desde que la
# ingesta arrancó, ±30 minutos de tolerancia distingue honestamente "tengo
# ~24h de historial" de "solo llevo unas horas encendido".
_VENTANA_24H = timedelta(hours=24)
_TOLERANCIA_24H = timedelta(minutes=30)

_SERIE_MAXIMA = 180  # 3 horas de velas de 1 minuto


def _mid_price(tick: Any) -> Decimal | None:
    if tick.bid is not None and tick.ask is not None:
        return (Decimal(tick.bid) + Decimal(tick.ask)) / 2
    if tick.last_price is not None:
        return Decimal(tick.last_price)
    return None


@router.get("/bitcoin/resumen")
async def get_bitcoin_summary(
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    repo = BinanceRepository(session)
    now = datetime.now(UTC)

    tick = await repo.latest_tick(symbol=DEFAULT_SYMBOL)
    precio_actual = _mid_price(tick) if tick is not None else None

    candles = await repo.list_recent_candles(
        provider="binance", symbol=DEFAULT_SYMBOL, interval="1m", before=now, limit=_SERIE_MAXIMA
    )
    candles_ascendentes = list(reversed(candles))

    variacion_24h: float | None = None
    if precio_actual is not None:
        objetivo = now - _VENTANA_24H
        candle_24h = await repo.list_recent_candles(
            provider="binance",
            symbol=DEFAULT_SYMBOL,
            interval="1m",
            before=objetivo + _TOLERANCIA_24H,
            limit=1,
        )
        if candle_24h and abs(candle_24h[0].open_time - objetivo) <= _TOLERANCIA_24H:
            base = Decimal(candle_24h[0].close)
            if base > 0:
                variacion_24h = round(float((precio_actual - base) / base * 100), 2)

    return {
        "simbolo": DEFAULT_SYMBOL,
        "precio_actual": float(round(precio_actual, 2)) if precio_actual is not None else None,
        "variacion_24h_porcentaje": variacion_24h,
        "actualizado_en": (
            tick.received_timestamp.isoformat() if tick is not None else None
        ),
        "serie_precios": [
            {
                "tiempo": candle.open_time.isoformat(),
                "precio": float(candle.close),
            }
            for candle in candles_ascendentes
        ],
    }
