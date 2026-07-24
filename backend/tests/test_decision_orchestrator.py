"""Prueba de integración: `DecisionOrchestrator` une dominio (fase 2),
variables (fase 5), calidad (fase 4) y el motor de decisión (fase 6) sobre
datos persistidos reales (no mocks de red — solo la base de datos, como en
producción)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain.entities import NormalizedMarket
from app.domain.enums import (
    Comparator,
    EventType,
    MarketCompatibility,
    MarketStatus,
    OperationalOutcome,
)
from app.repositories.binance_repository import BinanceRepository
from app.repositories.market_repository import MarketRepository
from app.repositories.market_snapshot_repository import KalshiQuote, MarketSnapshotRepository
from app.services.decision_orchestrator import DecisionOrchestrator, normalized_market_from_row
from app.services.initial_engine import MOTOR_INICIAL_VERSION

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


async def _create_market(session: AsyncSession, **overrides: object) -> int:
    defaults: dict[str, object] = dict(
        asset="BTC",
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        comparator=Comparator.GREATER_THAN,
        threshold=Decimal("100000"),
        threshold_high=None,
        window_start=NOW - timedelta(hours=1),
        window_end=NOW + timedelta(hours=1),
        resolution_source="CF Benchmarks BRTI",
        favorable_direction_yes=None,
        favorable_direction_no=None,
        horizon_seconds=7200,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    defaults.update(overrides)
    normalized = NormalizedMarket(**defaults)  # type: ignore[arg-type]
    market = await MarketRepository(session).upsert(
        external_ticker="KXBTC-TEST",
        series_ticker="KXBTC",
        title="¿Bitcoin estará por encima de $100,000?",
        subtitle="$100,000 or above",
        rules_text="r",
        status=MarketStatus.OPEN,
        normalized=normalized,
    )
    return market.id


async def test_no_data_at_all_is_missing_data(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    orchestrator = DecisionOrchestrator(db_session, _settings())
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.market_id == market_id
    assert result.record.outcome == OperationalOutcome.MISSING_DATA


async def test_with_a_single_tick_still_lacks_a_probability_anchor(
    db_session: AsyncSession,
) -> None:
    """Con un único tick no hay suficiente historial de precio para calcular
    ninguna volatilidad (`compute_realized_volatility` exige al menos 3
    puntos) — ni el motor inicial ni un modelo campeón podrían producir una
    probabilidad honesta con esto. Es, genuinamente, falta de datos
    indispensables del ciclo actual (sección 10), no falta de historial o de
    modelo entrenado."""

    market_id = await _create_market(db_session)
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    await MarketSnapshotRepository(db_session).record(
        KalshiQuote(
            market_id=market_id,
            provider_timestamp=NOW,
            yes_bid=Decimal("0.55"),
            yes_ask=Decimal("0.60"),
            no_bid=Decimal("0.40"),
            no_ask=Decimal("0.45"),
            yes_bid_size=Decimal("100"),
            yes_ask_size=Decimal("100"),
            last_price=Decimal("0.57"),
            volume=Decimal("1000"),
            open_interest=Decimal("500"),
        ),
        received_timestamp=NOW,
    )
    await BinanceRepository(db_session).record_tick(
        symbol="BTCUSDT",
        received_timestamp=NOW,
        bid=Decimal("99000"),
        ask=Decimal("99001"),
    )

    orchestrator = DecisionOrchestrator(
        db_session,
        _settings(stale_kalshi_seconds=60, stale_binance_seconds=60, min_market_depth=10),
    )
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.outcome == OperationalOutcome.MISSING_DATA
    assert result.record.reasons == ["NO_PROBABILITY_ANCHOR"]
    assert result.record.probability_market == Decimal("0.575")
    assert result.record.decision_origin == "MOTOR_INICIAL"
    assert result.record.operable is False


async def _seed_price_series(
    session: AsyncSession, *, start_price: Decimal, end_price: Decimal, ticks: int = 12
) -> None:
    """Serie de precios real y reproducible (sin datos inventados: son ticks
    con el mismo formato que persiste la ingesta real, solo que generados en
    la prueba en vez de recibidos de Binance) — suficiente historial dentro
    de la ventana de una hora para que `compute_realized_volatility` y
    `compute_recent_slope` dejen de devolver `None`."""

    repo = BinanceRepository(session)
    step = (end_price - start_price) / Decimal(ticks - 1)
    for i in range(ticks):
        price = start_price + step * i
        await repo.record_tick(
            symbol="BTCUSDT",
            received_timestamp=NOW - timedelta(minutes=(ticks - 1 - i) * 4),
            bid=price - Decimal("1"),
            ask=price + Decimal("1"),
        )


async def _seed_choppy_price_series(
    session: AsyncSession, *, center_price: Decimal, amplitude: Decimal, ticks: int = 16
) -> None:
    """Serie de precios con oscilación real (sube y baja alrededor de
    `center_price`), a diferencia de `_seed_price_series` (una línea recta
    perfectamente suave). Una línea recta sintética tiene una volatilidad
    realizada artificialmente cercana a cero -> el ancla estadística se
    satura a casi 0 o casi 1 incluso a una distancia mínima del umbral, algo
    que jamás ocurre con datos reales de mercado (que siempre traen ruido).
    Esta serie sí genera una volatilidad realista, para que "precio muy
    cerca del umbral" produzca honestamente una probabilidad cercana a 0.5."""

    repo = BinanceRepository(session)
    for i in range(ticks):
        offset = amplitude if i % 2 == 0 else -amplitude
        price = center_price + offset
        await repo.record_tick(
            symbol="BTCUSDT",
            received_timestamp=NOW - timedelta(minutes=(ticks - 1 - i) * 3),
            bid=price - Decimal("1"),
            ask=price + Decimal("1"),
        )


async def _seed_kalshi_quote(
    session: AsyncSession, market_id: int, *, yes_bid: Decimal, yes_ask: Decimal
) -> None:
    await MarketSnapshotRepository(session).record(
        KalshiQuote(
            market_id=market_id,
            provider_timestamp=NOW,
            yes_bid=yes_bid,
            yes_ask=yes_ask,
            no_bid=Decimal(1) - yes_ask,
            no_ask=Decimal(1) - yes_bid,
            yes_bid_size=Decimal("200"),
            yes_ask_size=Decimal("200"),
            last_price=(yes_bid + yes_ask) / 2,
            volume=Decimal("1000"),
            open_interest=Decimal("500"),
        ),
        received_timestamp=NOW,
    )


async def test_strong_bullish_evidence_produces_up_without_history_or_champion(
    db_session: AsyncSession,
) -> None:
    """Sección 14: "sin historial, evidencia alcista real produce SUBE".
    Precio muy por encima del umbral, subiendo de forma sostenida y con poco
    ruido -> alta probabilidad estadística de superar el umbral al cierre, y
    Kalshi todavía la subvalora -> ventaja suficiente para SUBE. Ningún
    modelo campeón ni historial resuelto participan en absoluto."""

    market_id = await _create_market(
        db_session, window_end=NOW + timedelta(hours=1), threshold=Decimal("100000")
    )
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    await _seed_price_series(
        db_session, start_price=Decimal("104200"), end_price=Decimal("105000")
    )
    await _seed_kalshi_quote(
        db_session, market_id, yes_bid=Decimal("0.50"), yes_ask=Decimal("0.55")
    )

    orchestrator = DecisionOrchestrator(
        db_session, _settings(stale_kalshi_seconds=120, stale_binance_seconds=120)
    )
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.outcome == OperationalOutcome.UP
    assert result.record.decision_origin == "MOTOR_INICIAL"
    assert result.record.model_version == MOTOR_INICIAL_VERSION
    assert result.record.operable is True
    assert result.record.probability_estimated is not None
    assert result.record.probability_estimated > Decimal("0.5")


async def test_strong_bearish_evidence_produces_down_without_history_or_champion(
    db_session: AsyncSession,
) -> None:
    """Sección 14: "sin historial, evidencia bajista real produce BAJA" —
    el espejo exacto del caso alcista, para confirmar que el motor inicial no
    tiene ningún sesgo estructural hacia SUBE."""

    market_id = await _create_market(
        db_session, window_end=NOW + timedelta(hours=1), threshold=Decimal("100000")
    )
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    await _seed_price_series(
        db_session, start_price=Decimal("95800"), end_price=Decimal("95000")
    )
    await _seed_kalshi_quote(
        db_session, market_id, yes_bid=Decimal("0.45"), yes_ask=Decimal("0.50")
    )

    orchestrator = DecisionOrchestrator(
        db_session, _settings(stale_kalshi_seconds=120, stale_binance_seconds=120)
    )
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.outcome == OperationalOutcome.DOWN
    assert result.record.decision_origin == "MOTOR_INICIAL"
    assert result.record.operable is True
    assert result.record.probability_estimated is not None
    assert result.record.probability_estimated < Decimal("0.5")


async def test_weak_evidence_near_threshold_produces_no_trade(db_session: AsyncSession) -> None:
    """Sección 14: "sin historial, evidencia contradictoria/débil produce
    NO OPERAR" — precio prácticamente sobre el umbral (probabilidad
    estadística cercana a 0.5) nunca debe forzarse a SUBE o BAJA."""

    market_id = await _create_market(
        db_session, window_end=NOW + timedelta(hours=1), threshold=Decimal("100000")
    )
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    await _seed_choppy_price_series(
        db_session, center_price=Decimal("100000"), amplitude=Decimal("150")
    )
    await _seed_kalshi_quote(
        db_session, market_id, yes_bid=Decimal("0.48"), yes_ask=Decimal("0.52")
    )

    orchestrator = DecisionOrchestrator(
        db_session, _settings(stale_kalshi_seconds=120, stale_binance_seconds=120)
    )
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.outcome == OperationalOutcome.NO_TRADE
    assert result.record.decision_origin == "MOTOR_INICIAL"
    assert result.record.operable is False
    # La decisión de no operar no es "falta de datos": la probabilidad se
    # calculó honestamente, solo estaba demasiado cerca de 0.5 o demasiado
    # cerca del precio de mercado para justificar una operación.
    assert result.record.probability_estimated is not None


async def test_absence_of_champion_model_alone_never_produces_missing_data(
    db_session: AsyncSession,
) -> None:
    """Sección 14: "sin historial, ausencia de modelo campeón no produce
    FALTAN DATOS" — con datos suficientes para el motor inicial, el
    resultado nunca es MISSING_DATA solo porque no hay ningún modelo
    entrenado todavía."""

    market_id = await _create_market(
        db_session, window_end=NOW + timedelta(hours=1), threshold=Decimal("100000")
    )
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    await _seed_choppy_price_series(
        db_session, center_price=Decimal("100000"), amplitude=Decimal("150")
    )
    await _seed_kalshi_quote(
        db_session, market_id, yes_bid=Decimal("0.48"), yes_ask=Decimal("0.52")
    )

    orchestrator = DecisionOrchestrator(
        db_session, _settings(stale_kalshi_seconds=120, stale_binance_seconds=120)
    )
    result = await orchestrator.run_for_market(market, as_of=NOW)

    assert result.record.outcome != OperationalOutcome.MISSING_DATA
    assert result.record.outcome != OperationalOutcome.VALIDATING


async def test_decision_records_accumulate_without_overwriting(db_session: AsyncSession) -> None:
    market_id = await _create_market(db_session)
    market = await MarketRepository(db_session).get_by_ticker("KXBTC-TEST")
    assert market is not None

    orchestrator = DecisionOrchestrator(db_session, _settings())
    first = await orchestrator.run_for_market(market, as_of=NOW)
    second = await orchestrator.run_for_market(market, as_of=NOW + timedelta(minutes=1))

    assert first.record.id != second.record.id
    assert first.record.market_id == second.record.market_id == market_id


def test_normalized_market_from_row_recomputes_favorable_directions() -> None:
    from app.models.market import Market

    row = Market(
        id=1,
        provider="kalshi",
        external_ticker="X",
        series_ticker="KXBTC",
        title="t",
        subtitle="s",
        rules_text="r",
        status=MarketStatus.OPEN,
        asset="BTC",
        open_time=NOW,
        close_time=NOW + timedelta(hours=1),
        resolution_source="Kalshi",
        threshold=Decimal("100000"),
        threshold_high=None,
        comparator=Comparator.GREATER_THAN,
        event_type=EventType.PRICE_ABOVE_THRESHOLD_AT_CLOSE,
        compatibility=MarketCompatibility.COMPATIBLE,
        incompatibility_reason=None,
        interpretation_confidence=1.0,
    )
    normalized = normalized_market_from_row(row)
    assert normalized.favorable_direction_yes is not None
    assert normalized.horizon_seconds == 3600
