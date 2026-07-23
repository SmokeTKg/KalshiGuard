# Auditoría de solo lectura

Versión en español de [`READ_ONLY_AUDIT.md`](../READ_ONLY_AUDIT.md), regenerada al final de la fase 4 (persistencia e ingesta). Generada anteriormente al final de la fase 3 (clientes de Kalshi/Binance) y la fase 1 (estado vacío, sin clientes todavía).

## Adición de la fase 4: un planificador en ejecución continua

La fase 4 agrega `IngestionJobs`/`build_scheduler`, que ejecutan cuatro tareas periódicas indefinidamente dentro del proceso de FastAPI. Esto se probó manualmente en vivo contra producción durante varios minutos (ver `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 4): cada solicitud externa observada en los registros fue `GET` (confirmado por el registro de solicitudes de `httpx`), y cada escritura ocurrió únicamente contra la base de datos SQLite local, nunca contra Kalshi o Binance. La búsqueda automática de verbos de escritura de esta auditoría cubre `app/ingestion/` y `app/workers/` igual que cualquier otro módulo.

## Método

- Automático: `backend/tests/test_read_only_guard.py`, ejecutado con `make audit-read-only`.
  - `ReadOnlyHttpClient` y `ReadOnlyWebSocketClient` lanzan `ReadOnlyViolationError` ante verbos/métodos de escritura (`post`/`put`/`patch`/`delete`/`request`/`stream`/`send`/`send_text`/`send_bytes`).
  - Busca en todos los archivos de `backend/app/**/*.py` verbos de escritura HTTP (`.post(`, `.put(`, `.patch(`, `.delete(`) y llamadas `ws*.send(` en cualquier parte del backend.
  - Verifica que `KalshiClient` no defina ningún método con "orderbook" en su nombre (ese endpoint exige autenticación — ver abajo).
- Manual: lectura completa de todos los archivos bajo `backend/app/clients/` y `backend/app/security/` al momento de esta auditoría.

## Archivos revisados

Todos los archivos bajo `backend/app/` en la fase 3, en particular los nuevos `app/clients/kalshi_client.py`, `app/clients/kalshi_mapper.py`, `app/clients/binance_client.py`, `app/clients/binance_orderbook.py`, y `app/security/readonly_websocket_client.py`.

## Dominios externos referenciados

- `external-api.kalshi.com` (REST, solo endpoints públicos: `/markets`, `/markets/{ticker}`, `/events`, `/series/{s}/markets/{t}/candlesticks`).
- `api.binance.com` (REST: `/api/v3/ticker/bookTicker`, `/api/v3/depth`, `/api/v3/klines`).
- `stream.binance.com:9443` (WebSocket, solo suscripción y recepción — URL de stream único, nunca envía un mensaje de suscripción).

Los endpoints autenticados de Kalshi (`GET /markets/{ticker}/orderbook`, y todos los canales de WebSocket) nunca se llaman en ninguna parte del código. Verificado tanto por las pruebas automáticas de grep/existencia de métodos como por revisión manual.

## Métodos HTTP/WS presentes

- API interna (`app/api/health.py`): solo `GET`.
- Cliente de Kalshi: solo `GET`, los cuatro métodos confirmados públicos (`security: []` en el propio esquema OpenAPI de Kalshi, verificado el 2026-07-22).
- Cliente de Binance: solo `GET`.
- WebSocket de Binance: solo recepción (`ReadOnlyWebSocketClient` nunca envía un mensaje; la URL de stream crudo empieza a emitir en cuanto se conecta).

## Rutas expuestas

Sin cambios respecto a la fase 1: `GET /api/v1/health`, `GET /api/v1/readiness`, `GET /api/v1/system/status`. No existen rutas de escritura. No existen rutas relacionadas con trading.

## Resultado

**APROBADA** — no hay código de ejecución de órdenes, no hay verbos de escritura contra dominios externos, no hay llamadas `send` de WebSocket, no hay acceso a cuentas privadas, no hay credenciales de trading en la configuración, y no se usan los endpoints autenticados de libro de órdenes o WebSocket de Kalshi. Este resultado se reverificará después de que la fase 4 conecte estos clientes a un proceso de ingesta en ejecución, y de nuevo en la auditoría final de la fase 10.

## Excepciones justificadas

Ninguna por ahora. La omisión deliberada del endpoint de libro de órdenes de Kalshi está documentada en `docs/DECISIONES_ARQUITECTONICAS.md` (D7) y `docs/FUENTES_DE_DATOS.md`.
