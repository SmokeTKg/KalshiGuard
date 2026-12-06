# Fuentes de datos

Documenta `backend/app/clients/` (fase 3). Todas las URL, campos y comportamientos aquí descritos se verificaron contra la documentación oficial vigente y, cuando fue posible, contra producción real, el **2026-07-22**. Estas cosas cambian con el tiempo — antes de confiar en un campo o endpoint no descrito aquí, vuelve a consultar la documentación oficial.

## Kalshi (`kalshi_client.py`, `kalshi_mapper.py`)

### Endpoints usados (todos públicos, `security: []`, sin autenticación)

| Método | Endpoint | Uso |
|---|---|---|
| GET | `/markets` | Descubrimiento y refresco de mercados; soporta `series_ticker`, `status`, `tickers`, `limit`, `cursor`. |
| GET | `/markets/{ticker}` | Metadatos completos de un mercado específico. |
| GET | `/events` | Descubrimiento por evento; soporta `series_ticker`, `status`. |
| GET | `/series/{series_ticker}/markets/{ticker}/candlesticks` | Velas (1, 60 o 1440 minutos). |

Base de producción: `https://external-api.kalshi.com/trade-api/v2` (host recomendado actual; `api.elections.kalshi.com` sigue funcionando solo por compatibilidad con clientes existentes).

### Endpoint deliberadamente NO usado: libro de órdenes

`GET /markets/{ticker}/orderbook` **exige autenticación** (encabezados `KALSHI-ACCESS-KEY`, `KALSHI-ACCESS-SIGNATURE`, `KALSHI-ACCESS-TIMESTAMP`), verificado directamente contra `docs.kalshi.com` el 2026-07-22. Igual ocurre con **toda** la API de WebSocket de Kalshi, incluidos canales nominalmente "públicos" como `ticker` o `trade`: la conexión exige las mismas cabeceras firmadas.

La sección 9.1 de la especificación es explícita: *"No uses endpoints privados."* y la sección 4.1: *"Los clientes de datos deben limitarse a: Solicitudes públicas de lectura."* Por lo tanto:

- `KalshiClient` no define ningún método de libro de órdenes (verificado por una prueba automática en `test_read_only_guard.py`).
- No existe un cliente WebSocket de Kalshi.
- KalshiGuard usa en su lugar el mejor precio de compra/venta y su tamaño, que **sí** vienen en la respuesta pública de `GET /markets`: `yes_bid_dollars`, `yes_ask_dollars`, `no_bid_dollars`, `no_ask_dollars`, `yes_bid_size_fp`, `yes_ask_size_fp`. Esto es "mejor compra y mejor venta" (sección 9.1), no el libro completo — una limitación real, documentada en `docs/LIMITACIONES.md`.
- Kalshi se consulta por sondeo periódico (`MARKET_REFRESH_SECONDS`) en vez de WebSocket, ya que sus mercados de Bitcoin no requieren la granularidad de milisegundos que sí necesita Binance.

### Forma real de un mercado (capturada en producción, ver `backend/tests/fixtures/kalshi_markets_open.json`)

Campos relevantes para `kalshi_mapper.map_market_to_raw_input`:

- `ticker`, `event_ticker`: no existe un campo `asset` separado; el activo se infiere de que el ticker/event_ticker empiece con `KXBTC` (serie de Bitcoin).
- `title`, `subtitle` (o `yes_sub_title`/`no_sub_title`): el título suele ser genérico para todo el evento (p. ej. "Bitcoin price range on Jul 23, 2026?"); el umbral específico está en el subtítulo (p. ej. "$75,250 or above").
- `strike_type`: valores reales observados: `greater`, `less`, `between`. También existen (no probados aún porque no aparecieron en mercados de Bitcoin observados) `greater_or_equal`, `less_or_equal`, `functional`, `custom`, `structured` — los dos primeros se tratan como `GREATER_THAN`/`LESS_THAN` (simplificación: la probabilidad de una igualdad exacta en un precio continuo es efectivamente cero); los últimos tres no tienen mapeo estructurado y caen al análisis de texto de `MarketDirectionInterpreter`.
- `floor_strike` / `cap_strike`: números (no strings) que dan el umbral estructurado. Para `between`, ambos deben estar presentes o el mercado no se trata como estructurado.
- `rules_primary`, `rules_secondary`: texto completo de las reglas. `rules_secondary` típicamente describe la fuente de precios oficial (en los mercados observados, el índice **CF Benchmarks Bitcoin Real-Time Index — BRTI**), así que se usa como `resolution_source` cuando existe.
- `open_time`, `close_time`, `expected_expiration_time`: ISO 8601 con sufijo `Z`; se parsean a `datetime` con zona UTC.
- `result`: vacío (`""`) mientras el mercado está abierto; `"yes"`/`"no"` en minúsculas una vez resuelto, con `status: "finalized"` (no `"settled"`, aunque ese sea el valor aceptado por el filtro de consulta). Relevante para `OutcomeResolver` (fase 7).

## Binance (`binance_client.py`, `binance_orderbook.py`)

### Endpoints usados (públicos)

| Método | Endpoint/Stream | Uso |
|---|---|---|
| GET | `/api/v3/ticker/bookTicker` | Mejor bid/ask y tamaño. |
| GET | `/api/v3/depth` | Instantánea inicial del libro de órdenes. |
| GET | `/api/v3/klines` | Velas. |
| WS | `wss://stream.binance.com:9443/ws/{symbol}@depth@{velocidad}ms` | Diferencias incrementales del libro ("raw stream": empieza a emitir en cuanto se conecta, sin enviar un mensaje de suscripción). |

Base REST: `https://api.binance.com`. Base WS: `wss://stream.binance.com:9443`.

### Reconstrucción del libro de órdenes (sección 9.2)

Implementada en `LocalOrderBook` (`binance_orderbook.py`) siguiendo el procedimiento oficial documentado en developers.binance.com/docs/binance-spot-api-docs/web-socket-streams:

1. Los eventos que llegan antes de tener una instantánea se almacenan en búfer.
2. Al cargar la instantánea (`lastUpdateId`, `bids`, `asks`), se descartan del búfer los eventos cuyo `u` (final_update_id) sea ≤ `lastUpdateId`.
3. El primer evento aplicado debe cumplir `U <= lastUpdateId + 1 <= u` (puede abarcar el punto de la instantánea, no exige igualdad exacta).
4. Cada evento posterior debe tener `U == u_anterior + 1`; si no, se marca `GAP_DETECTED` y el libro deja de aceptar actualizaciones hasta llamar a `reset_for_resync()` y volver a pedir una instantánea completa. Nunca se seguye actualizando un libro con un hueco sin detectar.

Probado exhaustivamente con eventos sintéticos (flujo normal, buffering previo a la instantánea, descarte de eventos viejos, detección de huecos, resincronización) y con la forma exacta de payload real de Binance (`DepthUpdateEvent.from_raw`).

## Verificación realizada

- Documentación oficial consultada el 2026-07-22 (Kalshi: `docs.kalshi.com`; Binance: `developers.binance.com/docs/binance-spot-api-docs`).
- Conectividad de red confirmada desde este entorno hacia ambos proveedores.
- `KalshiClient` y `BinanceClient` reales (no solo `curl`) ejecutados contra producción: se descargaron mercados reales de la serie `KXBTC`, se mapearon con `kalshi_mapper` y se interpretaron con `MarketDirectionInterpreter` de punta a punta; se obtuvo el mejor bid/ask real y una instantánea real del libro de BTCUSDT.
- Las pruebas automatizadas (`pytest`) usan `httpx.MockTransport` con una captura real de Kalshi (`fixtures/kalshi_markets_open.json`) y payloads sintéticos para Binance, para que la suite sea determinista y no dependa de la disponibilidad de proveedores externos en cada ejecución.
