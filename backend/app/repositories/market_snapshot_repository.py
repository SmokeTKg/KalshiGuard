"""Repositorio de `MarketSnapshot` (sección 14.2), con protección contra duplicados
mediante un hash de contenido (sección 10: "Protección contra duplicados")."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market_snapshot import MarketSnapshot


@dataclass(frozen=True)
class KalshiQuote:
    market_id: int
    provider_timestamp: datetime
    yes_bid: Decimal
    yes_ask: Decimal
    no_bid: Decimal
    no_ask: Decimal
    yes_bid_size: Decimal
    yes_ask_size: Decimal
    last_price: Decimal | None
    volume: Decimal
    open_interest: Decimal
    raw_payload: dict[str, Any] | None = None


def _compute_content_hash(quote: KalshiQuote) -> str:
    fingerprint = "|".join(
        str(part)
        for part in (
            quote.market_id,
            quote.provider_timestamp.isoformat(),
            quote.yes_bid,
            quote.yes_ask,
            quote.no_bid,
            quote.no_ask,
            quote.last_price,
            quote.volume,
            quote.open_interest,
        )
    )
    return hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()


class MarketSnapshotRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self, quote: KalshiQuote, received_timestamp: datetime
    ) -> MarketSnapshot | None:
        """Persiste una observación. Devuelve `None` sin escribir nada si un
        registro con el mismo hash de contenido para este mercado ya existe
        (evita duplicados cuando el sondeo obtiene la misma cotización dos veces)."""

        content_hash = _compute_content_hash(quote)
        existing = await self._session.execute(
            select(MarketSnapshot).where(
                MarketSnapshot.market_id == quote.market_id,
                MarketSnapshot.content_hash == content_hash,
            )
        )
        if existing.scalar_one_or_none() is not None:
            return None

        spread = quote.yes_ask - quote.yes_bid
        depth = quote.yes_bid_size + quote.yes_ask_size

        snapshot = MarketSnapshot(
            market_id=quote.market_id,
            provider_timestamp=quote.provider_timestamp,
            received_timestamp=received_timestamp,
            yes_bid=quote.yes_bid,
            yes_ask=quote.yes_ask,
            no_bid=quote.no_bid,
            no_ask=quote.no_ask,
            yes_bid_size=quote.yes_bid_size,
            yes_ask_size=quote.yes_ask_size,
            last_price=quote.last_price,
            volume=quote.volume,
            open_interest=quote.open_interest,
            spread=spread,
            depth=depth,
            raw_payload=quote.raw_payload,
            content_hash=content_hash,
        )
        self._session.add(snapshot)
        await self._session.flush()
        return snapshot

    async def latest_for_market(self, market_id: int) -> MarketSnapshot | None:
        # Desempata por id cuando dos observaciones comparten el mismo
        # provider_timestamp (el orden de inserción no está garantizado de otra forma).
        result = await self._session.execute(
            select(MarketSnapshot)
            .where(MarketSnapshot.market_id == market_id)
            .order_by(MarketSnapshot.provider_timestamp.desc(), MarketSnapshot.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def latest_received_timestamp(self) -> datetime | None:
        """Antigüedad de la observación más reciente entre todos los mercados
        (sección 37: estado del sistema — usa `received_timestamp`, cuándo la
        obtuvimos nosotros, no `provider_timestamp`)."""

        result = await self._session.execute(
            select(MarketSnapshot.received_timestamp)
            .order_by(MarketSnapshot.received_timestamp.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
