"""`GET /kalshi/resumen` (mejora de interfaz): expone al frontend los datos
públicos de Kalshi que la ingesta ya persiste (fase 4, `MarketSnapshot`) para
el mercado actual — el mismo mercado que resuelve `GET /decisions/latest`.

Solo lectura sobre la base de datos local: NO hace ninguna llamada a Kalshi
(la ingesta periódica ya lo hace). Cada campo es `None` honestamente cuando
el dato real todavía no existe; "precio_no" solo se deriva de "precio_yes"
porque en un mercado binario de Kalshi ambos son complementarios por
construcción (no_price = 1 - yes_price), no una aproximación inventada.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import get_session
from app.models.market import Market
from app.presentation.spanish_dictionary import market_status_text
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import MarketSnapshotRepository

router = APIRouter(tags=["kalshi"])


async def _resolve_market(session: AsyncSession, market_id: str | None) -> Market | None:
    if market_id:
        return await MarketRepository(session).get_by_ticker(market_id)
    markets = await MarketRepository(session).list_open_compatible()
    return markets[0] if markets else None


def _float_or_none(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


@router.get("/kalshi/resumen")
async def get_kalshi_summary(
    market_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    market = await _resolve_market(session, market_id)
    if market is None:
        return {"disponible": False}

    snapshot = await MarketSnapshotRepository(session).latest_for_market(market.id)

    tiempo_restante: int | None = None
    if market.close_time is not None:
        tiempo_restante = max(0, int((market.close_time - datetime.now(UTC)).total_seconds()))

    if snapshot is None:
        return {
            "disponible": False,
            "mercado_id": market.external_ticker,
            "estado": market_status_text(market.status),
            "tiempo_restante_segundos": tiempo_restante,
        }

    precio_yes = _float_or_none(snapshot.last_price)
    precio_no = round(1 - precio_yes, 4) if precio_yes is not None else None
    liquidez_dollars = (
        snapshot.raw_payload.get("liquidity_dollars") if snapshot.raw_payload else None
    )

    return {
        "disponible": True,
        "mercado_id": market.external_ticker,
        "estado": market_status_text(market.status),
        "precio_yes": precio_yes,
        "precio_no": precio_no,
        "mejor_compra": _float_or_none(snapshot.yes_bid),
        "mejor_venta": _float_or_none(snapshot.yes_ask),
        "diferencial": _float_or_none(snapshot.spread),
        "volumen": _float_or_none(snapshot.volume),
        "liquidez": float(liquidez_dollars) if liquidez_dollars is not None else None,
        "actualizado_en": snapshot.received_timestamp.isoformat(),
        "tiempo_restante_segundos": tiempo_restante,
    }
