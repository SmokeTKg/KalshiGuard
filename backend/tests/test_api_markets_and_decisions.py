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
from app.domain.enums import (
    Comparator,
    DataQualityLevel,
    EventType,
    FavoredSide,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
    RiskLevel,
)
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
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository

NOW = datetime(2026, 1, 1, tzinfo=UTC)
# Los endpoints reales usan `datetime.now(UTC)` (hora real de ejecución), no
# `NOW`, para decidir si un mercado sigue vigente (`MarketRepository.
# list_open_compatible` ahora también filtra por `close_time`) — un cierre
# fijo en el pasado simulado haría que estos mercados de prueba dejaran de
# verse como abiertos en cuanto el reloj real pase de `NOW`.
FAR_FUTURE_CLOSE = datetime(2099, 1, 1, tzinfo=UTC)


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
            window_end=FAR_FUTURE_CLOSE,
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


@pytest_asyncio.fixture
async def client_with_session() -> AsyncIterator[
    tuple[AsyncClient, async_sessionmaker[AsyncSession]]
]:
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

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, session_factory

    app.dependency_overrides.clear()
    await engine.dispose()


def _normalized_market() -> NormalizedMarket:
    return NormalizedMarket(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=NOW,
        window_end=FAR_FUTURE_CLOSE,
        resolution_source="Kalshi",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=None,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )


async def test_history_filters_by_estado_across_all_markets(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = client_with_session
    async with session_factory() as session:
        market_a = await MarketRepository(session).upsert(
            external_ticker="KXBTC-A",
            series_ticker="KXBTC",
            title="Pregunta A",
            subtitle="s",
            rules_text="r",
            status=MarketStatus.CLOSED,
            normalized=_normalized_market(),
        )
        market_b = await MarketRepository(session).upsert(
            external_ticker="KXBTC-B",
            series_ticker="KXBTC",
            title="Pregunta B",
            subtitle="s",
            rules_text="r",
            status=MarketStatus.OPEN,
            normalized=_normalized_market(),
        )
        decision_repo = DecisionRecordRepository(session)
        hit_record = await decision_repo.create(
            market_id=market_a.id,
            timestamp_decision=NOW,
            outcome=OperationalOutcome.UP,
            risk=RiskLevel.LOW,
            data_quality=DataQualityLevel.GOOD,
            reasons=["SUFFICIENT_EDGE_YES"],
            favored_side=FavoredSide.YES,
        )
        await decision_repo.attach_resolution(
            hit_record, official_outcome=FavoredSide.YES, resolved_at=NOW
        )
        await decision_repo.create(
            market_id=market_b.id,
            timestamp_decision=NOW,
            outcome=OperationalOutcome.VALIDATING,
            risk=RiskLevel.LOW,
            data_quality=DataQualityLevel.GOOD,
            reasons=["NO_CHAMPION_MODEL"],
        )
        await session.commit()

    all_history = await client.get("/api/v1/decisions/history")
    assert len(all_history.json()["decisiones"]) == 2

    only_hits = await client.get("/api/v1/decisions/history", params={"estado": "ACERTADA"})
    body = only_hits.json()
    assert len(body["decisiones"]) == 1
    assert body["decisiones"][0]["mercado"]["id"] == "KXBTC-A"
    assert body["decisiones"][0]["estado"] == "ACERTADA"
    assert body["decisiones"][0]["modelo"] == "Sin modelo entrenado (validación en curso)"

    only_pending = await client.get("/api/v1/decisions/history", params={"estado": "PENDIENTE"})
    assert len(only_pending.json()["decisiones"]) == 1

    only_a = await client.get("/api/v1/decisions/history", params={"market_id": "KXBTC-A"})
    assert len(only_a.json()["decisiones"]) == 1


async def test_metrics_reports_sample_size_alongside_every_rate(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = client_with_session
    async with session_factory() as session:
        market = await MarketRepository(session).upsert(
            external_ticker="KXBTC-METRICS",
            series_ticker="KXBTC",
            title="t",
            subtitle="s",
            rules_text="r",
            status=MarketStatus.CLOSED,
            normalized=_normalized_market(),
        )
        decision_repo = DecisionRecordRepository(session)
        hit = await decision_repo.create(
            market_id=market.id,
            timestamp_decision=NOW,
            outcome=OperationalOutcome.UP,
            risk=RiskLevel.LOW,
            data_quality=DataQualityLevel.GOOD,
            reasons=["SUFFICIENT_EDGE_YES"],
            favored_side=FavoredSide.YES,
        )
        await decision_repo.attach_resolution(
            hit, official_outcome=FavoredSide.YES, resolved_at=NOW
        )
        miss = await decision_repo.create(
            market_id=market.id,
            timestamp_decision=NOW,
            outcome=OperationalOutcome.DOWN,
            risk=RiskLevel.LOW,
            data_quality=DataQualityLevel.GOOD,
            reasons=["SUFFICIENT_EDGE_NO"],
            favored_side=FavoredSide.NO,
        )
        await decision_repo.attach_resolution(
            miss, official_outcome=FavoredSide.YES, resolved_at=NOW
        )
        await session.commit()

    response = await client.get("/api/v1/decisions/metrics")
    body = response.json()
    assert body["tamano_muestra"] == 2
    assert body["conteos"] == {"acertadas": 1, "incorrectas": 1, "abstenciones": 0}
    assert body["precision_senales_porcentaje"] == 50
    assert body["cobertura_porcentaje"] == 100
    # Sin probabilidad estimada real (NoChampionModel), la calibración no se
    # inventa: tamaño de muestra 0 y métricas en None.
    assert body["calibracion"]["tamano_muestra"] == 0
    assert body["calibracion"]["brier_score"] is None
