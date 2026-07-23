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
        """Persiste una observación. Si la última instantánea de este mercado
        tiene exactamente el mismo contenido, no inserta una fila nueva
        (deduplicación, sección 44) pero SÍ actualiza su `received_timestamp`:
        volver a observar una cotización que no cambió sigue siendo una
        observación fresca y exitosa. Sin esa actualización, un mercado
        ilíquido cuyo mejor precio no se mueve durante minutos parecía
        "desconectado" para `DataQualityService` (que mide frescura por
        `received_timestamp`) y toda decisión sobre él terminaba en
        `FALTAN DATOS` — el mismo error conceptual que el arreglo de
        `provider_timestamp` de la fase 6, una capa más abajo. Devuelve
        `None` cuando no insertó fila nueva.

        La comparación es solo contra la instantánea MÁS RECIENTE (no contra
        cualquier fila histórica): si el precio va de A a B y vuelve a A, la
        tercera observación inserta una fila nueva en vez de retocar la fila
        antigua de A — el historial sigue siendo append-only salvo por el
        refresco de frescura de la fila vigente."""

        content_hash = _compute_content_hash(quote)
        latest = await self.latest_for_market(quote.market_id)
        if latest is not None and latest.content_hash == content_hash:
            latest.received_timestamp = received_timestamp
            latest.provider_timestamp = quote.provider_timestamp
            await self._session.flush()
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
