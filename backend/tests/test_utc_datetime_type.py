"""Prueba de regresión para `UTCDateTime` (sección 9.3: "todo el sistema
interno debe usar UTC"). SQLite no conserva el desplazamiento de zona horaria
de un `datetime` al leer de vuelta un valor guardado; sin este tipo, cualquier
código que compare un `datetime` leído de la base de datos contra uno
"aware" (como `datetime.now(UTC)`) lanza `TypeError: can't compare
offset-naive and offset-aware datetimes` — como ocurrió al construir un
`FeatureVector` (fase 5) a partir de datos reales ingeridos en SQLite.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.binance_tick import BinanceTick
from app.repositories.binance_repository import BinanceRepository


async def test_datetime_read_back_from_sqlite_is_utc_aware(db_session: AsyncSession) -> None:
    repo = BinanceRepository(db_session)
    now = datetime.now(UTC)
    await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=now,
        bid=Decimal("1"),
        ask=Decimal("2"),
    )

    result = await db_session.execute(select(BinanceTick))
    tick = result.scalar_one()

    assert tick.received_timestamp.tzinfo is not None
    # Se puede comparar directamente contra un datetime "aware" sin lanzar.
    assert tick.received_timestamp <= now + timedelta(seconds=1)


async def test_naive_datetime_written_is_assumed_utc(db_session: AsyncSession) -> None:
    """Si algún código todavía construye un datetime naive (sin tzinfo) antes de
    persistirlo, `UTCDateTime` lo trata como UTC en vez de dejar que el driver
    decida — evita ambigüedad silenciosa."""

    repo = BinanceRepository(db_session)
    naive_now = datetime.now(UTC).replace(tzinfo=None)
    await repo.record_tick(
        symbol="BTCUSDT",
        received_timestamp=naive_now,  # type: ignore[arg-type]
        bid=Decimal("1"),
        ask=Decimal("2"),
    )

    result = await db_session.execute(select(BinanceTick))
    tick = result.scalar_one()

    assert tick.received_timestamp.tzinfo is not None
    assert tick.received_timestamp.replace(tzinfo=None) == naive_now
