"""Entidades del dominio de interpretación de mercados (sección 7 de la especificación).

Estos dataclasses son deliberadamente independientes de cualquier proveedor
concreto: `RawMarketInput` es lo que un adaptador de Kalshi (fase 3) deberá
construir a partir de la respuesta real de la API, y `NormalizedMarket` es lo
que el resto del sistema (variables, motor de decisión) consume.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.enums import Comparator, EventType, MarketCompatibility, PriceDirection


@dataclass(frozen=True)
class RawMarketInput:
    """Metadatos crudos de un mercado, antes de interpretar (sección 7).

    `structured_threshold*` debe usarse cuando el proveedor entrega un umbral
    ya estructurado (por ejemplo, `floor_strike`/`cap_strike` de Kalshi) en vez
    de depender de texto libre. Cuando está presente, tiene prioridad absoluta
    sobre cualquier heurística de texto.
    """

    title: str
    subtitle: str = ""
    rules_text: str = ""
    resolution_source: str = ""
    open_time: datetime | None = None
    close_time: datetime | None = None
    resolution_time: datetime | None = None
    asset: str = ""
    symbol: str = ""
    timezone: str = "UTC"
    structured_comparator: Comparator | None = None
    structured_threshold: Decimal | None = None
    structured_threshold_high: Decimal | None = None


@dataclass(frozen=True)
class NormalizedMarket:
    """Representación semántica normalizada de un mercado (sección 7)."""

    asset: str
    event_type: EventType
    comparator: Comparator | None
    threshold: Decimal | None
    threshold_high: Decimal | None
    window_start: datetime | None
    window_end: datetime | None
    resolution_source: str
    favorable_direction_yes: PriceDirection | None
    favorable_direction_no: PriceDirection | None
    horizon_seconds: int | None
    compatibility: MarketCompatibility
    incompatibility_reason: str | None
    interpretation_confidence: float

    @property
    def is_compatible(self) -> bool:
        return self.compatibility == MarketCompatibility.COMPATIBLE
