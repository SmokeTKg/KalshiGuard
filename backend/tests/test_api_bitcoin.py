"""Pruebas de `GET /bitcoin/resumen` (`app/api/bitcoin.py`): expone datos ya
persistidos por la ingesta, con `None` honesto para lo que no existe todavía."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.bitcoin import get_bitcoin_summary
from app.repositories.binance_repository import BinanceRepository


def _kline(open_time: datetime, close: str) -> list[object]:
    ms = int(open_time.timestamp() * 1000)
    return [ms, "64000", "64100", "63900", close, "12.5", 0, "0", 42]


async def test_empty_database_returns_honest_nulls(db_session: AsyncSession) -> None:
    resumen = await get_bitcoin_summary(session=db_session)

    assert resumen["precio_actual"] is None
    assert resumen["variacion_24h_porcentaje"] is None
    assert resumen["actualizado_en"] is None
    assert resumen["serie_precios"] == []


async def test_price_comes_from_latest_tick_mid(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    now = datetime.now(UTC)
    await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=now - timedelta(seconds=30),
        bid=Decimal("63000"),
        ask=Decimal("63002"),
    )
    await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=now,
        bid=Decimal("64000"),
        ask=Decimal("64002"),
    )

    resumen = await get_bitcoin_summary(session=db_session)

    assert resumen["precio_actual"] == 64001.0  # punto medio del tick más reciente
    assert resumen["actualizado_en"] is not None
    # Sin ~24 horas de velas, la variación se declara no disponible, nunca se
    # aproxima con menos historial.
    assert resumen["variacion_24h_porcentaje"] is None


async def test_series_is_ascending_and_variation_needs_a_day_of_candles(
    db_session: AsyncSession,
) -> None:
    repo = BinanceRepository(db_session)
    now = datetime.now(UTC)
    await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=now,
        bid=Decimal("66000"),
        ask=Decimal("66000"),
    )
    for minutes_ago, close in [(3, "65900"), (2, "65950"), (1, "66000")]:
        await repo.record_candle(
            provider="binance",
            symbol="BTCUSDT",
            interval="1m",
            raw_kline=_kline(now - timedelta(minutes=minutes_ago), close),
        )
    # Una vela de hace ~24 horas habilita la variación real.
    await repo.record_candle(
        provider="binance",
        symbol="BTCUSDT",
        interval="1m",
        raw_kline=_kline(now - timedelta(hours=24), "60000"),
    )

    resumen = await get_bitcoin_summary(session=db_session)

    precios = [punto["precio"] for punto in resumen["serie_precios"]]
    tiempos = [punto["tiempo"] for punto in resumen["serie_precios"]]
    assert precios[-3:] == [65900.0, 65950.0, 66000.0]
    assert tiempos == sorted(tiempos)  # ascendente, listo para graficar
    assert resumen["variacion_24h_porcentaje"] == 10.0  # (66000 - 60000) / 60000


async def test_variation_is_null_when_the_closest_candle_is_too_far_from_24h(
    db_session: AsyncSession,
) -> None:
    repo = BinanceRepository(db_session)
    now = datetime.now(UTC)
    await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=now,
        bid=Decimal("66000"),
        ask=Decimal("66000"),
    )
    # La vela más antigua es de hace 20 horas: fuera de la tolerancia de ±30
    # minutos alrededor de las 24 horas — variación honestamente no disponible.
    await repo.record_candle(
        provider="binance",
        symbol="BTCUSDT",
        interval="1m",
        raw_kline=_kline(now - timedelta(hours=20), "60000"),
    )

    resumen = await get_bitcoin_summary(session=db_session)

    assert resumen["variacion_24h_porcentaje"] is None
