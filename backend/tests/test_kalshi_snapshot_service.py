from __future__ import annotations

import json
from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.kalshi_client import KalshiClient
from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.ingestion.kalshi_snapshot_service import KalshiSnapshotService
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import MarketSnapshotRepository
from app.security.readonly_http_client import ReadOnlyHttpClient

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXTURE_MARKET = json.loads(
    (FIXTURES_DIR / "kalshi_markets_open.json").read_text(encoding="utf-8")
)["markets"][0]


async def _seed_market(session: AsyncSession):
    normalized = NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=None,
        threshold_high=None,
        window_start=None,
        window_end=None,
        resolution_source="Kalshi",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    return await MarketRepository(session).upsert(
        external_ticker=FIXTURE_MARKET["ticker"],
        series_ticker="KXBTC",
        title=FIXTURE_MARKET["title"],
        subtitle=FIXTURE_MARKET["subtitle"],
        rules_text=FIXTURE_MARKET["rules_primary"],
        status=MarketStatus.OPEN,
        normalized=normalized,
    )


async def test_refresh_market_persists_a_real_fixture_quote(db_session: AsyncSession) -> None:
    market = await _seed_market(db_session)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/trade-api/v2/markets/{market.external_ticker}"
        return httpx.Response(200, json={"market": FIXTURE_MARKET})

    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(
        base_url="https://external-api.kalshi.com/trade-api/v2", transport=transport
    )
    service = KalshiSnapshotService(
        KalshiClient(http_client=http_client), MarketSnapshotRepository(db_session)
    )

    snapshot = await service.refresh_market(market)

    assert snapshot is not None
    assert str(snapshot.yes_ask) == FIXTURE_MARKET["yes_ask_dollars"]


async def test_refresh_market_is_idempotent_for_unchanged_quote(db_session: AsyncSession) -> None:
    market = await _seed_market(db_session)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"market": FIXTURE_MARKET})

    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(
        base_url="https://external-api.kalshi.com/trade-api/v2", transport=transport
    )
    service = KalshiSnapshotService(
        KalshiClient(http_client=http_client), MarketSnapshotRepository(db_session)
    )

    first = await service.refresh_market(market)
    second = await service.refresh_market(market)

    assert first is not None
    assert second is None
