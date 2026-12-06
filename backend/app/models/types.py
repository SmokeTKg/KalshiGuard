"""Tipos de columna compartidos.

`UTCDateTime` envuelve `DateTime(timezone=True)` y garantiza ida y vuelta en
UTC sin importar el motor de base de datos. SQLite no conserva el
desplazamiento de zona horaria al leer de vuelta un valor (lo devuelve como un
`datetime` naive), a diferencia de PostgreSQL. La sección 9.3 de la especificación
exige que "todo el sistema interno use UTC"; este tipo hace esa garantía
explícita en la capa de persistencia en vez de dejar que cada consumidor (aquí
la fase 5, y las fases 6-9 más adelante) tenga que recordar normalizar
manualmente un datetime que podría o no traer tzinfo según el motor usado.

No requiere una migración: el tipo físico de columna (`DATETIME`/`TIMESTAMPTZ`)
no cambia, solo el procesamiento en la capa de aplicación al escribir/leer.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return self._to_utc(value)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return self._to_utc(value)

    @staticmethod
    def _to_utc(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
