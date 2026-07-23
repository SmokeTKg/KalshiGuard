"""Repositorio de `Market` (sección 14.1): upsert idempotente por `external_ticker`."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import NormalizedMarket
from app.domain.enums import MarketStatus
from app.models.decision_record import DecisionRecord
from app.models.market import Market


def _serialize_normalized(normalized: NormalizedMarket) -> dict[str, Any]:
    payload = asdict(normalized)
    for key, value in payload.items():
        if hasattr(value, "isoformat"):
            payload[key] = value.isoformat()
        else:
            payload[key] = str(value) if value is not None else None
    return payload


class MarketRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_ticker(self, external_ticker: str) -> Market | None:
        result = await self._session.execute(
            select(Market).where(Market.external_ticker == external_ticker)
        )
        return result.scalar_one_or_none()

    async def upsert(
        self,
        *,
        external_ticker: str,
        series_ticker: str,
        title: str,
        subtitle: str,
        rules_text: str,
        status: MarketStatus,
        normalized: NormalizedMarket,
    ) -> Market:
        """Crea o actualiza el registro de un mercado a partir de su interpretación
        más reciente. Idempotente: llamar dos veces con los mismos datos no crea
        duplicados, solo actualiza `updated_at` y los campos cambiados."""

        market = await self.get_by_ticker(external_ticker)
        if market is None:
            market = Market(external_ticker=external_ticker)
            self._session.add(market)

        market.series_ticker = series_ticker
        market.title = title
        market.subtitle = subtitle
        market.rules_text = rules_text
        market.status = status
        market.asset = normalized.asset
        market.open_time = normalized.window_start
        market.close_time = normalized.window_end
        market.resolution_source = normalized.resolution_source
        market.threshold = normalized.threshold
        market.threshold_high = normalized.threshold_high
        market.comparator = normalized.comparator
        market.event_type = normalized.event_type
        market.compatibility = normalized.compatibility
        market.incompatibility_reason = normalized.incompatibility_reason
        market.interpretation_confidence = normalized.interpretation_confidence
        market.semantic_snapshot = _serialize_normalized(normalized)

        await self._session.flush()
        return market

    async def list_open_compatible(self) -> list[Market]:
        result = await self._session.execute(
            select(Market).where(
                Market.status == MarketStatus.OPEN,
            )
        )
        return list(result.scalars().all())

    async def list_closed_with_unresolved_decisions(
        self, before: datetime | None = None
    ) -> list[Market]:
        """Mercados cuyo cierre ya pasó y que tienen al menos un `DecisionRecord`
        todavía sin resolver (sección 31: candidatos para `OutcomeResolver`)."""

        stmt = (
            select(Market)
            .join(DecisionRecord, DecisionRecord.market_id == Market.id)
            .where(DecisionRecord.resolved.is_(False))
            .distinct()
        )
        if before is not None:
            stmt = stmt.where(Market.close_time <= before)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
