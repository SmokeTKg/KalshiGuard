"""Pruebas de los endpoints de mercados y decisiones (sección 33), incluida la
prueba de idioma español mínima sobre una respuesta real de la API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.domain.entities import NormalizedMarket
from app.domain.enums import Comparator, EventType, MarketCompatibility, MarketStatus
from app.main import app
from app.models import (
    audit_event,  # noqa: F401
    binance_orderbook,  # noqa: F401
    binance_tick,  # noqa: F401
    candle,  # noqa: F401
    data_quality_event,  # noqa: F401
    decision_record,  # noqa: F401
    feature_vector,  # noqa: F401
    market,  # noqa: F401
    market_snapshot,  # noqa: F401
)
from app.models.base import Base, get_session
from app.repositories.market_repository import MarketRepository

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest_asyncio.fixture
async def client_with_market() -> AsyncIterator[tuple[AsyncClient, int]]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session

    async with session_factory() as seed_session:
        normalized = NormalizedMarket(
            asset="BTC",
            event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
            comparator=Comparator.GREATER_THAN,
            threshold=Decimal("100000"),
            threshold_high=None,
            window_start=NOW,
            window_end=NOW,
            resolution_source="Kalshi",
            favorable_direction_yes=None,
            favorable_direction_no=None,
            horizon_seconds=None,
            compatibility=MarketCompatibility.COMPATIBLE,
            incompatibility_reason=None,
            interpretation_confidence=1.0,
        )
        market_row = await MarketRepository(seed_session).upsert(
            external_ticker="KXBTC-TEST",
            series_ticker="KXBTC",
            title="¿Bitcoin estará por encima de $100,000?",
            subtitle="$100,000 or above",
            rules_text="r",
            status=MarketStatus.OPEN,
            normalized=normalized,
        )
        await seed_session.commit()
        market_id = market_row.id

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, market_id

    app.dependency_overrides.clear()
    await engine.dispose()


async def test_list_markets_returns_the_seeded_market(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    response = await client.get("/api/v1/markets")
    assert response.status_code == 200
    body = response.json()
    assert len(body["mercados"]) == 1
    assert body["mercados"][0]["id"] == "KXBTC-TEST"


async def test_get_market_returns_the_question_in_spanish(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    response = await client.get("/api/v1/markets/KXBTC-TEST")
    assert response.status_code == 200
    assert response.json()["pregunta"] == "¿Bitcoin estará por encima de $100,000?"


async def test_get_market_404_for_unknown_ticker(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    response = await client.get("/api/v1/markets/DOES-NOT-EXIST")
    assert response.status_code == 404


async def test_market_presentation_computes_a_decision_on_demand(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    response = await client.get("/api/v1/markets/KXBTC-TEST/presentation")
    assert response.status_code == 200
    body = response.json()
    # Sin datos de Kalshi/Binance persistidos, la calidad es insuficiente ->
    # FALTAN DATOS (un resultado honesto, no un error).
    assert body["resultado"]["codigo"] == "FALTAN DATOS"
    assert body["aviso"].startswith("Esta herramienta ofrece análisis probabilístico")


async def test_latest_decision_auto_selects_the_only_open_market(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    response = await client.get("/api/v1/decisions/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["mercado"]["id"] == "KXBTC-TEST"


async def test_decision_history_accumulates_across_requests(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    await client.get("/api/v1/decisions/latest")
    response = await client.get("/api/v1/decisions/history", params={"market_id": "KXBTC-TEST"})
    assert response.status_code == 200
    body = response.json()
    assert len(body["decisiones"]) >= 1
    assert body["decisiones"][0]["codigo"] == "FALTAN DATOS"


async def test_no_english_leaks_into_the_presentation_response(
    client_with_market: tuple[AsyncClient, int],
) -> None:
    client, _ = client_with_market
    response = await client.get("/api/v1/markets/KXBTC-TEST/presentation")
    serialized = response.text
    for forbidden in ("MISSING_DATA", "GOOD", "OPEN", "None"):
        assert forbidden not in serialized
