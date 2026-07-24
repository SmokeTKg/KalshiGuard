"""`OutcomeResolver` (sección 31): busca el resultado oficial de Kalshi para
mercados cerrados que todavía tienen decisiones sin resolver.

Nunca usa el movimiento de Binance como sustituto del resultado oficial
(prohibido explícitamente por la sección 31) — la única fuente de verdad es
`KalshiClient.get_market`, el mismo endpoint público usado en el resto del
sistema.

Reintenta de forma segura por diseño, no por lógica adicional: un mercado sin
resultado final todavía (`status` distinto de `finalized` o `result` vacío)
simplemente no se toca en esta ejecución, y la siguiente ejecución periódica
lo vuelve a intentar. Un mercado ya resuelto nunca se reprocesa porque
`MarketRepository.list_closed_with_unresolved_decisions` solo devuelve
mercados con registros donde `resolved is False`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.kalshi_client import KalshiClient
from app.domain.enums import FavoredSide, MarketStatus
from app.models.market import Market
from app.repositories.decision_record_repository import DecisionRecordRepository
from app.repositories.market_repository import MarketRepository

_KALSHI_RESULT_TO_SIDE = {"yes": FavoredSide.YES, "no": FavoredSide.NO}
_FINAL_STATUSES = frozenset({"finalized", "settled"})


@dataclass(frozen=True)
class MarketResolutionOutcome:
    market_ticker: str
    official_outcome: FavoredSide
    records_resolved: int


@dataclass(frozen=True)
class ResolutionRunSummary:
    markets_checked: int
    markets_resolved: int
    records_resolved: int
    not_final_yet: int = 0
    errors: list[str] = field(default_factory=list)


class OutcomeResolver:
    def __init__(self, session: AsyncSession, kalshi_client: KalshiClient) -> None:
        self._session = session
        self._kalshi_client = kalshi_client
        self._market_repository = MarketRepository(session)
        self._decision_repository = DecisionRecordRepository(session)

    async def resolve_pending(self, as_of: datetime | None = None) -> ResolutionRunSummary:
        as_of = as_of or datetime.now(UTC)
        markets = await self._market_repository.list_closed_with_unresolved_decisions(before=as_of)

        markets_resolved = 0
        records_resolved = 0
        not_final_yet = 0
        errors: list[str] = []

        for market in markets:
            try:
                outcome = await self._resolve_one_market(market, as_of)
            except Exception as exc:  # noqa: BLE001 — un mercado con error no debe detener a los demás
                errors.append(f"{market.external_ticker}: {exc}")
                continue

            if outcome is None:
                not_final_yet += 1
                continue

            markets_resolved += 1
            records_resolved += outcome.records_resolved
            await self._session.commit()

        return ResolutionRunSummary(
            markets_checked=len(markets),
            markets_resolved=markets_resolved,
            records_resolved=records_resolved,
            not_final_yet=not_final_yet,
            errors=errors,
        )

    async def _resolve_one_market(
        self, market: Market, as_of: datetime
    ) -> MarketResolutionOutcome | None:
        raw_market = await self._kalshi_client.get_market(market.external_ticker)
        official_side = self._extract_official_outcome(raw_market)
        if official_side is None:
            return None

        unresolved = await self._decision_repository.list_unresolved_for_market(market.id)
        for record in unresolved:
            await self._decision_repository.attach_resolution(
                record, official_outcome=official_side, resolved_at=as_of
            )

        # Sin esto, `market.status` se queda en ABIERTO para siempre — nada
        # más en el sistema lo actualiza una vez que Kalshi ya no lo lista
        # como abierto (causa real, confirmada con
        # `scripts/diagnostico_historial.py`, de que el ciclo de decisión
        # siguiera evaluando miles de mercados ya resueltos en cada ejecución).
        market.status = MarketStatus.RESOLVED
        await self._session.flush()

        return MarketResolutionOutcome(
            market_ticker=market.external_ticker,
            official_outcome=official_side,
            records_resolved=len(unresolved),
        )

    @staticmethod
    def _extract_official_outcome(raw_market: dict[str, object]) -> FavoredSide | None:
        status = str(raw_market.get("status", "")).lower()
        result = str(raw_market.get("result", "")).lower()
        if status not in _FINAL_STATUSES:
            return None
        return _KALSHI_RESULT_TO_SIDE.get(result)
