"""Fixtures compartidas: motor SQLite en memoria para pruebas de repositorios."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.models import (
    audit_event,  # noqa: F401
    binance_orderbook,  # noqa: F401
    binance_tick,  # noqa: F401
    candle,  # noqa: F401
    data_quality_event,  # noqa: F401
    decision_record,  # noqa: F401
    drift_event,  # noqa: F401
    feature_vector,  # noqa: F401
    market,  # noqa: F401
    market_snapshot,  # noqa: F401
    trained_model,  # noqa: F401
    training_run,  # noqa: F401
)
from app.models.base import Base


@pytest_asyncio.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def db_session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield async_sessionmaker(engine, expire_on_commit=False)

    await engine.dispose()
