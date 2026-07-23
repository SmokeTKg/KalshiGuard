from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.config import Settings, get_settings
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
    trained_model,  # noqa: F401
    training_run,  # noqa: F401
)
from app.models.base import Base, get_session
from app.repositories.binance_repository import BinanceRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import KalshiQuote, MarketSnapshotRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.decision_orchestrator import DEFAULT_SYMBOL

NOW = datetime(2026, 1, 1, tzinfo=UTC)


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


@pytest.mark.asyncio
async def test_health_returns_ok() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["estado"] == "ok"
    assert "marca_temporal" in body


@pytest.mark.asyncio
async def test_readiness_reports_database() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/readiness")
    assert response.status_code == 200
    assert "base_de_datos" in response.json()


async def test_system_status_has_no_english_leakage(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = client_with_session
    response = await client.get("/api/v1/system/status")
    body = response.json()
    assert body["modelo"] == "VALIDACIÓN EN CURSO"


async def test_system_status_reports_disconnected_with_no_data(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = client_with_session
    response = await client.get("/api/v1/system/status")
    body = response.json()
    assert body["kalshi_conectado"] is False
    assert body["binance_conectado"] is False
    assert body["datos_actualizados"] is False
    assert body["ultima_actualizacion"] is None
    # Sin ningún mercado abierto, la deriva se reporta honestamente en vez de
    # ocultarse: cero mercados abiertos es una señal real (sección 25).
    assert body["deriva"] == "CAMBIO IMPORTANTE DETECTADO"


async def test_system_status_reports_connected_with_fresh_data(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = client_with_session
    ahora = datetime.now(UTC)
    async with session_factory() as session:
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
        market_row = await MarketRepository(session).upsert(
            external_ticker="KXBTC-TEST",
            series_ticker="KXBTC",
            title="¿Bitcoin estará por encima de $100,000?",
            subtitle="$100,000 or above",
            rules_text="r",
            status=MarketStatus.OPEN,
            normalized=normalized,
        )
        await session.flush()

        await MarketSnapshotRepository(session).record(
            KalshiQuote(
                market_id=market_row.id,
                provider_timestamp=ahora - timedelta(minutes=5),
                yes_bid=Decimal("0.40"),
                yes_ask=Decimal("0.45"),
                no_bid=Decimal("0.55"),
                no_ask=Decimal("0.60"),
                yes_bid_size=Decimal("10"),
                yes_ask_size=Decimal("10"),
                last_price=Decimal("0.42"),
                volume=Decimal("100"),
                open_interest=Decimal("100"),
            ),
            received_timestamp=ahora,
        )
        await BinanceRepository(session).record_tick(
            symbol=DEFAULT_SYMBOL,
            received_timestamp=ahora,
            bid=Decimal("65000"),
            ask=Decimal("65001"),
        )
        await session.commit()

    response = await client.get("/api/v1/system/status")
    body = response.json()
    assert body["kalshi_conectado"] is True
    assert body["binance_conectado"] is True
    assert body["datos_actualizados"] is True
    assert body["ultima_actualizacion"] is not None


async def test_system_status_reports_model_approved_once_a_champion_exists(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = client_with_session
    ahora = datetime.now(UTC)
    async with session_factory() as session:
        registry = ModelRegistryRepository(session)
        candidate = await registry.register_candidate(
            version="logistic_regression_calibrated_test",
            algorithm="logistic_regression_calibrated",
            training_run_id=None,
            feature_names=["btc_return_5m"],
            metrics={"mean_brier_score": 0.1},
            artifact_path="data/models/test.joblib",
            artifact_hash="deadbeef",
            trained_at=ahora,
        )
        await registry.promote_to_champion(candidate, reason="prueba", promoted_at=ahora)
        await session.commit()

    response = await client.get("/api/v1/system/status")
    assert response.json()["modelo"] == "MODELO APROBADO"


async def test_system_status_reports_no_drift_with_enough_open_markets(
    client_with_session: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_factory = client_with_session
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
    async with session_factory() as session:
        await MarketRepository(session).upsert(
            external_ticker="KXBTC-STATUS-TEST",
            series_ticker="KXBTC",
            title="t",
            subtitle="s",
            rules_text="r",
            status=MarketStatus.OPEN,
            normalized=normalized,
        )
        await session.commit()

    async def override_settings() -> Settings:
        return Settings(_env_file=None, drift_min_expected_open_markets=1)  # type: ignore[call-arg]

    app.dependency_overrides[get_settings] = override_settings
    try:
        response = await client.get("/api/v1/system/status")
    finally:
        del app.dependency_overrides[get_settings]

    assert response.json()["deriva"] == "SIN CAMBIOS RELEVANTES"
