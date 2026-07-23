from __future__ import annotations

import json
from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.kalshi_client import KalshiClient
from app.domain.enums import EventType, MarketCompatibility, MarketStatus
from app.ingestion.market_discovery_service import MarketDiscoveryService, map_kalshi_status
from app.repositories.market_repository import MarketRepository
from app.security.readonly_http_client import ReadOnlyHttpClient

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXTURE = json.loads((FIXTURES_DIR / "kalshi_markets_open.json").read_text(encoding="utf-8"))


def _service_with_fixture(session: AsyncSession) -> MarketDiscoveryService:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=FIXTURE)

    transport = httpx.MockTransport(handler)
    http_client = ReadOnlyHttpClient(
        base_url="https://external-api.kalshi.com/trade-api/v2", transport=transport
    )
    kalshi_client = KalshiClient(http_client=http_client)
    return MarketDiscoveryService(kalshi_client, MarketRepository(session))


async def test_discover_and_store_persists_all_real_fixture_markets(
    db_session: AsyncSession,
) -> None:
    service = _service_with_fixture(db_session)
    stored = await service.discover_and_store(status="open")

    assert len(stored) == 3
    tickers = {m.external_ticker for m in stored}
    assert tickers == {m["ticker"] for m in FIXTURE["markets"]}

    greater_market = next(
        m for m in stored if m.event_type == EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE
    )
    assert greater_market.compatibility == MarketCompatibility.COMPATIBLE
    assert greater_market.status == MarketStatus.OPEN


async def test_discover_and_store_twice_is_idempotent(db_session: AsyncSession) -> None:
    service = _service_with_fixture(db_session)
    first_pass = await service.discover_and_store(status="open")
    second_pass = await service.discover_and_store(status="open")

    first_ids = sorted(m.id for m in first_pass)
    second_ids = sorted(m.id for m in second_pass)
    assert first_ids == second_ids  # mismos registros, no duplicados


def test_map_kalshi_status() -> None:
    assert map_kalshi_status("active") == MarketStatus.OPEN
    assert map_kalshi_status("open") == MarketStatus.OPEN
    assert map_kalshi_status("finalized") == MarketStatus.RESOLVED
    assert map_kalshi_status("settled") == MarketStatus.RESOLVED
    assert map_kalshi_status("paused") == MarketStatus.CLOSED
    assert map_kalshi_status("unopened") == MarketStatus.CLOSED
    assert map_kalshi_status(None) == MarketStatus.CLOSED
    assert map_kalshi_status("totally-unknown-value") == MarketStatus.CLOSED
