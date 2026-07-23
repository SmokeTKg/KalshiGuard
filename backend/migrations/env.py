from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import get_settings

# Importa aquí todos los módulos de modelos para que Base.metadata los conozca,
# a medida que se agreguen en fases posteriores.
from app.models import (  # noqa: F401  (necesarios para el registro de metadata)
    audit_event,
    binance_orderbook,
    binance_tick,
    candle,
    data_quality_event,
    decision_record,
    drift_event,
    feature_vector,
    market,
    market_snapshot,
    trained_model,
    training_run,
)
from app.models.base import Base, get_engine

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Nota para revisiones futuras generadas con --autogenerate: si una columna usa
# `UTCDateTime` (app/models/types.py), Alembic renderiza el tipo cualificado
# (`app.models.types.UTCDateTime(...)`) pero NO agrega el import
# correspondiente al archivo de migración generado — hay que añadirlo a mano
# (`import app.models.types`) o la migración falla con `NameError: name 'app'
# is not defined` al ejecutarla.


def run_migrations_offline() -> None:
    url = get_settings().database_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable: AsyncEngine = get_engine()
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
