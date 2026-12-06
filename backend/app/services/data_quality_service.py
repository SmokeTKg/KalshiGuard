"""`DataQualityService` (sección 15 de la especificación).

Evalúa la calidad de los datos disponibles para un mercado en un instante
dado y devuelve un nivel cerrado (`BUENA`/`ACEPTABLE`/`INSUFICIENTE`) más la
lista de incidentes detectados. Una calidad `INSUFICIENTE` debe bloquear
cualquier señal operativa (el motor de decisión, fase 6, es responsable de
aplicar esa regla; este servicio solo diagnostica).

No expone códigos internos al usuario: los mensajes que produce ya están en
español y siguen los ejemplos de la sección 15, pero la decisión de qué
mostrar en la interfaz sigue siendo responsabilidad exclusiva de
`DecisionPresentationService` (fase 6).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.clients.binance_orderbook import OrderBookSyncState
from app.config import Settings
from app.domain.enums import DataQualityEventType, DataQualityLevel


@dataclass(frozen=True)
class QualityAssessmentInput:
    now: datetime
    kalshi_timestamp: datetime | None
    kalshi_yes_bid: Decimal | None
    kalshi_yes_ask: Decimal | None
    kalshi_depth: Decimal | None
    binance_timestamp: datetime | None
    binance_bid: Decimal | None
    binance_ask: Decimal | None
    binance_orderbook_state: OrderBookSyncState | None


@dataclass(frozen=True)
class QualityIssue:
    event_type: DataQualityEventType
    source: str
    message: str


@dataclass(frozen=True)
class QualityAssessment:
    level: DataQualityLevel
    issues: list[QualityIssue] = field(default_factory=list)

    @property
    def blocks_signal(self) -> bool:
        return self.level == DataQualityLevel.INSUFFICIENT


_SEVERE_ISSUES = frozenset(
    {
        DataQualityEventType.STALE_DATA,
        DataQualityEventType.CROSSED_BOOK,
        DataQualityEventType.SEQUENCE_GAP,
    }
)


class DataQualityService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def assess(self, data: QualityAssessmentInput) -> QualityAssessment:
        issues: list[QualityIssue] = []

        issues.extend(self._check_staleness(data))
        issues.extend(self._check_crossed_books(data))
        issues.extend(self._check_depth(data))
        issues.extend(self._check_spread(data))
        issues.extend(self._check_sequence(data))
        issues.extend(self._check_temporal_alignment(data))

        level = self._level_for(issues)
        return QualityAssessment(level=level, issues=issues)

    def _check_staleness(self, data: QualityAssessmentInput) -> list[QualityIssue]:
        issues: list[QualityIssue] = []
        if data.kalshi_timestamp is None:
            issues.append(
                QualityIssue(
                    DataQualityEventType.STALE_DATA,
                    "kalshi",
                    "No se pudo conectar con Kalshi.",
                )
            )
        else:
            age = (data.now - data.kalshi_timestamp).total_seconds()
            if age > self._settings.stale_kalshi_seconds:
                issues.append(
                    QualityIssue(
                        DataQualityEventType.STALE_DATA,
                        "kalshi",
                        "La información de Kalshi tiene retraso.",
                    )
                )

        if data.binance_timestamp is None:
            issues.append(
                QualityIssue(
                    DataQualityEventType.STALE_DATA,
                    "binance",
                    "No se pudo conectar con Binance.",
                )
            )
        else:
            age = (data.now - data.binance_timestamp).total_seconds()
            if age > self._settings.stale_binance_seconds:
                issues.append(
                    QualityIssue(
                        DataQualityEventType.STALE_DATA,
                        "binance",
                        "El libro de órdenes de Bitcoin perdió continuidad y se está actualizando.",
                    )
                )
        return issues

    def _check_crossed_books(self, data: QualityAssessmentInput) -> list[QualityIssue]:
        issues: list[QualityIssue] = []
        if (
            data.kalshi_yes_bid is not None
            and data.kalshi_yes_ask is not None
            and data.kalshi_yes_bid > data.kalshi_yes_ask
        ):
            issues.append(
                QualityIssue(
                    DataQualityEventType.CROSSED_BOOK,
                    "kalshi",
                    "El precio de Kalshi presenta una inconsistencia interna (libro cruzado).",
                )
            )
        if (
            data.binance_bid is not None
            and data.binance_ask is not None
            and data.binance_bid > data.binance_ask
        ):
            issues.append(
                QualityIssue(
                    DataQualityEventType.CROSSED_BOOK,
                    "binance",
                    "El precio de Binance presenta una inconsistencia interna (libro cruzado).",
                )
            )
        return issues

    def _check_depth(self, data: QualityAssessmentInput) -> list[QualityIssue]:
        if data.kalshi_depth is None or data.kalshi_depth < self._settings.min_market_depth:
            return [
                QualityIssue(
                    DataQualityEventType.INSUFFICIENT_DEPTH,
                    "kalshi",
                    "Falta profundidad suficiente para evaluar este mercado.",
                )
            ]
        return []

    def _check_spread(self, data: QualityAssessmentInput) -> list[QualityIssue]:
        if data.kalshi_yes_bid is None or data.kalshi_yes_ask is None:
            return []
        spread = data.kalshi_yes_ask - data.kalshi_yes_bid
        if spread > Decimal(str(self._settings.max_market_spread)):
            return [
                QualityIssue(
                    DataQualityEventType.WIDE_SPREAD,
                    "kalshi",
                    "El diferencial de precios de este mercado es demasiado amplio.",
                )
            ]
        return []

    def _check_sequence(self, data: QualityAssessmentInput) -> list[QualityIssue]:
        if data.binance_orderbook_state in (
            OrderBookSyncState.GAP_DETECTED,
            OrderBookSyncState.AWAITING_SNAPSHOT,
        ):
            return [
                QualityIssue(
                    DataQualityEventType.SEQUENCE_GAP,
                    "binance",
                    "El libro de órdenes de Bitcoin perdió continuidad y se está actualizando.",
                )
            ]
        return []

    def _check_temporal_alignment(self, data: QualityAssessmentInput) -> list[QualityIssue]:
        if data.kalshi_timestamp is None or data.binance_timestamp is None:
            return []
        misalignment = abs((data.kalshi_timestamp - data.binance_timestamp).total_seconds())
        # Usa el menor de los dos umbrales de antigüedad: si usáramos el mayor,
        # la desalineación nunca podría dispararse sin que ya hubiera disparado
        # antes el chequeo de antigüedad individual de la fuente más estricta.
        threshold = min(self._settings.stale_kalshi_seconds, self._settings.stale_binance_seconds)
        if misalignment > threshold:
            return [
                QualityIssue(
                    DataQualityEventType.TEMPORAL_MISALIGNMENT,
                    "cross",
                    "Los datos de Kalshi y Binance no están sincronizados en el tiempo.",
                )
            ]
        return []

    @staticmethod
    def _level_for(issues: list[QualityIssue]) -> DataQualityLevel:
        if any(issue.event_type in _SEVERE_ISSUES for issue in issues):
            return DataQualityLevel.INSUFFICIENT
        if issues:
            return DataQualityLevel.ACCEPTABLE
        return DataQualityLevel.GOOD
