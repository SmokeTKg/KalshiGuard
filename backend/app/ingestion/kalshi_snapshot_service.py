"""Persistencia periódica de cotizaciones de Kalshi (sección 14.2, 43)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from app.clients.kalshi_client import KalshiClient
from app.models.market import Market
from app.models.market_snapshot import MarketSnapshot
from app.repositories.market_snapshot_repository import KalshiQuote, MarketSnapshotRepository


def _parse_kalshi_timestamp(value: str | None, fallback: datetime) -> datetime:
    if not value:
        return fallback
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _decimal_or_none(value: object) -> Decimal | None:
    if value in (None, ""):
        return None
    return Decimal(str(value))


class KalshiSnapshotService:
    def __init__(
        self, kalshi_client: KalshiClient, snapshot_repository: MarketSnapshotRepository
    ) -> None:
        self._kalshi_client = kalshi_client
        self._snapshot_repository = snapshot_repository

    async def refresh_market(self, market: Market) -> MarketSnapshot | None:
        raw = await self._kalshi_client.get_market(market.external_ticker)
        received_at = datetime.now(UTC)
        quote = KalshiQuote(
            market_id=market.id,
            provider_timestamp=_parse_kalshi_timestamp(raw.get("updated_time"), received_at),
            yes_bid=Decimal(str(raw.get("yes_bid_dollars", "0"))),
            yes_ask=Decimal(str(raw.get("yes_ask_dollars", "0"))),
            no_bid=Decimal(str(raw.get("no_bid_dollars", "0"))),
            no_ask=Decimal(str(raw.get("no_ask_dollars", "0"))),
            yes_bid_size=Decimal(str(raw.get("yes_bid_size_fp", "0"))),
            yes_ask_size=Decimal(str(raw.get("yes_ask_size_fp", "0"))),
            last_price=_decimal_or_none(raw.get("last_price_dollars")),
            volume=Decimal(str(raw.get("volume_fp", "0"))),
            open_interest=Decimal(str(raw.get("open_interest_fp", "0"))),
            raw_payload=raw,
        )
        return await self._snapshot_repository.record(quote, received_timestamp=received_at)
