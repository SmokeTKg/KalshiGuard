"""Construye un conjunto de datos histórico etiquetado a partir de mercados de
Kalshi ya liquidados (sección 20: objetivos predictivos; sección 22, paso 1:
"Seleccionar únicamente observaciones resueltas").

No usa la base de datos operativa de KalshiGuard: reconstruye todo desde las
APIs públicas de Kalshi y Binance, con velas históricas en vez del libro de
órdenes en vivo (ver `app/ml/feature_keys.py` para el subconjunto de variables
que esto permite calcular). Reutiliza exactamente el mismo intérprete de
mercados (fase 2) y el mismo `build_feature_vector` (fase 5) que usa el
sistema en vivo, para que un ejemplo de entrenamiento sea matemáticamente
idéntico a como se vería una decisión real en ese instante.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx

from app.clients.binance_client import BinanceClient
from app.clients.kalshi_client import KalshiClient
from app.clients.kalshi_mapper import map_market_to_raw_input
from app.domain.enums import EventType, MarketCompatibility
from app.domain.market_direction_interpreter import MarketDirectionInterpreter
from app.features.feature_vector_builder import FeatureVectorInputs, build_feature_vector
from app.features.price_series import candles_to_price_points
from app.ml.feature_keys import TRAINABLE_FEATURE_KEYS
from app.models.candle import Candle
from app.models.market_snapshot import MarketSnapshot

_BINANCE_HISTORY_BUFFER_SECONDS = 70 * 60  # cubre la ventana de 1h de volatilidad + margen
_BINANCE_SYMBOL = "BTCUSDT"
_REQUEST_PACING_SECONDS = 0.05  # ser un buen ciudadano de las APIs públicas
_DEFAULT_CONCURRENCY = 3
_MAX_RETRIES = 6
_RETRY_BASE_DELAY_SECONDS = 1.0

async def _with_retry[T](call: Callable[[], Awaitable[T]]) -> T:
    """Reintenta con retroceso exponencial solo ante `429 Too Many Requests`.

    Construir un conjunto de entrenamiento hace muchas más solicitudes en poco
    tiempo que la ingesta en vivo (que sondea a un ritmo fijo y modesto,
    sección 43) — se observó en vivo contra producción que Kalshi empieza a
    responder 429 con una concurrencia de 8 solicitudes simultáneas. Cualquier
    otro código de error se propaga de inmediato, sin reintentar."""

    for attempt in range(_MAX_RETRIES):
        try:
            return await call()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 429 or attempt == _MAX_RETRIES - 1:
                raise
            await asyncio.sleep(_RETRY_BASE_DELAY_SECONDS * (2**attempt))
    raise AssertionError("unreachable")  # pragma: no cover


@dataclass(frozen=True)
class TrainingExample:
    ticker: str
    decision_time: datetime
    close_time: datetime
    horizon_seconds: int
    event_type: EventType
    label_yes: bool
    market_probability: float | None
    features: dict[str, float | None]


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _parse_candle(raw_kline: list[Any]) -> Candle:
    open_time_ms, open_, _high, _low, close, _volume = raw_kline[0:6]
    return Candle(
        provider="binance",
        symbol=_BINANCE_SYMBOL,
        interval="1m",
        open_time=datetime.fromtimestamp(open_time_ms / 1000, tz=UTC),
        open=Decimal(str(open_)),
        high=Decimal(str(raw_kline[2])),
        low=Decimal(str(raw_kline[3])),
        close=Decimal(str(close)),
        volume=Decimal(str(raw_kline[5])),
        is_final=True,
    )


def _kalshi_candle_to_snapshot(market_id: int, raw_candle: dict[str, Any]) -> MarketSnapshot | None:
    yes_bid_dollars = raw_candle.get("yes_bid", {}).get("close_dollars")
    yes_ask_dollars = raw_candle.get("yes_ask", {}).get("close_dollars")
    if yes_bid_dollars is None or yes_ask_dollars is None:
        return None
    yes_bid = Decimal(str(yes_bid_dollars))
    yes_ask = Decimal(str(yes_ask_dollars))
    timestamp = datetime.fromtimestamp(raw_candle["end_period_ts"], tz=UTC)
    return MarketSnapshot(
        market_id=market_id,
        provider_timestamp=timestamp,
        received_timestamp=timestamp,
        yes_bid=yes_bid,
        yes_ask=yes_ask,
        # Un mercado binario liquida NO = 1 - SÍ por construcción (verificado
        # contra una cotización real de Kalshi: yes_bid=0, yes_ask=0.05,
        # no_bid=0.95, no_ask=1 -> no_bid = 1 - yes_ask, no_ask = 1 - yes_bid).
        no_bid=Decimal(1) - yes_ask,
        no_ask=Decimal(1) - yes_bid,
        yes_bid_size=Decimal(0),
        yes_ask_size=Decimal(0),
        spread=yes_ask - yes_bid,
        depth=Decimal(0),
        content_hash="",
    )


class DatasetBuilder:
    """Reconstruye ejemplos de entrenamiento reales a partir de las APIs
    públicas de Kalshi y Binance. No requiere ninguna base de datos."""

    def __init__(self, kalshi_client: KalshiClient, binance_client: BinanceClient) -> None:
        self._kalshi = kalshi_client
        self._binance = binance_client
        self._interpreter = MarketDirectionInterpreter()
        self.last_build_failures: list[str] = []

    async def _list_settled_markets(
        self, series_ticker: str, since: datetime, limit_markets: int
    ) -> list[dict[str, Any]]:
        async def _fetch_page(cursor: str | None) -> dict[str, Any]:
            async def _call() -> dict[str, Any]:
                return await self._kalshi.list_markets(
                    series_ticker=series_ticker, status="settled", limit=1000, cursor=cursor
                )

            return await _with_retry(_call)

        collected: list[dict[str, Any]] = []
        cursor: str | None = None
        while len(collected) < limit_markets:
            response = await _fetch_page(cursor)
            markets = response.get("markets", [])
            if not markets:
                break
            for market in markets:
                close_time = _parse_ts(market["close_time"])
                if close_time < since:
                    return collected
                if market.get("result") in ("yes", "no"):
                    collected.append(market)
            cursor = response.get("cursor")
            if not cursor:
                break
            await asyncio.sleep(_REQUEST_PACING_SECONDS)
        return collected[:limit_markets]

    async def _binance_price_points(self, decision_time: datetime) -> list[Any]:
        start = decision_time - timedelta(seconds=_BINANCE_HISTORY_BUFFER_SECONDS)
        raw_klines = await _with_retry(
            lambda: self._binance.get_klines(
                symbol=_BINANCE_SYMBOL,
                interval="1m",
                start_time_ms=int(start.timestamp() * 1000),
                end_time_ms=int(decision_time.timestamp() * 1000),
                limit=1000,
            )
        )
        candles = [_parse_candle(k) for k in raw_klines]
        return candles_to_price_points(candles)

    async def _kalshi_snapshot_history(
        self, ticker: str, series_ticker: str, open_time: datetime, decision_time: datetime
    ) -> list[MarketSnapshot]:
        raw = await _with_retry(
            lambda: self._kalshi.get_candlesticks(
                series_ticker=series_ticker,
                ticker=ticker,
                start_ts=int(open_time.timestamp()),
                end_ts=int(decision_time.timestamp()),
                period_interval=1,
            )
        )
        snapshots = [
            snapshot
            for candle in raw.get("candlesticks", [])
            if (snapshot := _kalshi_candle_to_snapshot(0, candle)) is not None
            and snapshot.provider_timestamp <= decision_time
        ]
        return sorted(snapshots, key=lambda s: s.provider_timestamp)

    async def build_example(
        self,
        market: dict[str, Any],
        *,
        series_ticker: str,
        decision_offset_seconds: int,
        probability_band: tuple[float, float] | None = None,
    ) -> TrainingExample | None:
        raw_input = map_market_to_raw_input(market)
        normalized = self._interpreter.interpret(raw_input)
        if normalized.compatibility != MarketCompatibility.COMPATIBLE:
            return None
        if normalized.window_start is None or normalized.window_end is None:
            return None

        decision_time = normalized.window_end - timedelta(seconds=decision_offset_seconds)
        if decision_time <= normalized.window_start:
            return None

        snapshot_history = await self._kalshi_snapshot_history(
            ticker=str(market["ticker"]),
            series_ticker=series_ticker,
            open_time=normalized.window_start,
            decision_time=decision_time,
        )
        await asyncio.sleep(_REQUEST_PACING_SECONDS)
        if not snapshot_history:
            return None
        kalshi_snapshot = snapshot_history[-1]

        if probability_band is not None:
            # Evita la llamada (más cara) de velas de Binance para mercados
            # que el propio mercado ya consideraba prácticamente decididos en
            # el instante de la decisión — la gran mayoría en la práctica (ver
            # docs/VALIDACION_MODELOS.md): esos ejemplos se descartarían de
            # todas formas, así que comprobar el precio de Kalshi primero
            # ahorra aproximadamente la mitad de las solicitudes de red en una
            # construcción de conjunto de datos a gran escala.
            yes_mid = float((kalshi_snapshot.yes_bid + kalshi_snapshot.yes_ask) / 2)
            low, high = probability_band
            if not (low <= yes_mid <= high):
                return None

        price_points = await self._binance_price_points(decision_time)
        await asyncio.sleep(_REQUEST_PACING_SECONDS)
        if not price_points:
            return None

        feature_vector = build_feature_vector(
            market_id=0,
            inputs=FeatureVectorInputs(
                as_of=decision_time,
                market=normalized,
                binance_price_points=price_points,
                kalshi_snapshot=kalshi_snapshot,
                kalshi_snapshot_history=snapshot_history,
            ),
        )
        features = {
            key: _to_float(feature_vector.values.get(key)) for key in TRAINABLE_FEATURE_KEYS
        }

        return TrainingExample(
            ticker=str(market["ticker"]),
            decision_time=decision_time,
            close_time=normalized.window_end,
            horizon_seconds=normalized.horizon_seconds or decision_offset_seconds,
            event_type=normalized.event_type,
            label_yes=market["result"] == "yes",
            market_probability=_to_float(feature_vector.values.get("kalshi_yes_mid")),
            features=features,
        )

    async def build(
        self,
        *,
        series_ticker: str = "KXBTC",
        lookback_hours: int = 72,
        decision_offset_seconds: int = 900,
        limit_markets: int = 400,
        concurrency: int = _DEFAULT_CONCURRENCY,
        probability_band: tuple[float, float] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[TrainingExample]:
        """`on_progress(completed, total)` se llama después de cada mercado
        procesado — construir un conjunto de datos grande contra las APIs
        públicas reales de Kalshi y Binance puede tardar minutos, y sin una
        señal de avance es indistinguible de un proceso colgado."""

        since = datetime.now(UTC) - timedelta(hours=lookback_hours)
        markets = await self._list_settled_markets(series_ticker, since, limit_markets)

        semaphore = asyncio.Semaphore(concurrency)
        failures: list[str] = []
        completed = 0
        progress_lock = asyncio.Lock()

        async def _build_one(market: dict[str, Any]) -> TrainingExample | None:
            nonlocal completed
            async with semaphore:
                try:
                    result = await self.build_example(
                        market,
                        series_ticker=series_ticker,
                        decision_offset_seconds=decision_offset_seconds,
                        probability_band=probability_band,
                    )
                except httpx.HTTPStatusError as exc:
                    # Un mercado que sigue fallando tras agotar los reintentos
                    # de `_with_retry` no debe descartar el resto del lote
                    # (mismo principio que `_kalshi_snapshots_body`, fase 4:
                    # un fallo parcial no bloquea a los demás).
                    failures.append(f"{market.get('ticker', '?')}: {exc}")
                    result = None
            async with progress_lock:
                completed += 1
                if on_progress is not None:
                    on_progress(completed, len(markets))
            return result

        results = await asyncio.gather(*(_build_one(market) for market in markets))
        self.last_build_failures = failures
        examples = [example for example in results if example is not None]
        return sorted(examples, key=lambda e: e.decision_time)
