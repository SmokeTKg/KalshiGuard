# Auditoría de solo lectura

Versión en español de [`READ_ONLY_AUDIT.md`](../READ_ONLY_AUDIT.md).
Regeneración final al término de la fase 10 (auditoría final). Regenerada
anteriormente al final de la fase 4 (persistencia e ingesta), la fase 3
(clientes de Kalshi/Binance) y la fase 1 (estado vacío, sin clientes
todavía).

## Qué cambió desde la auditoría de la fase 4

- **Fase 7** (`OutcomeResolver`, `app/services/outcome_resolver.py`): llama
  únicamente a `KalshiClient.get_market` (`GET /markets/{ticker}`) para
  obtener el resultado oficial de un mercado cerrado — nunca a Binance
  (sección 31 de la especificación: la resolución de resultados debe usar el
  resultado que Kalshi mismo declara, no una comprobación de precio
  independiente).
- **Fase 8** (`app/ml/`, `backend/scripts/train_model.py`): introduce el
  primer código del backend *fuera* de `app/` que habla con APIs externas
  reales — `DatasetBuilder` llama a `KalshiClient.list_markets`/
  `get_candlesticks` y a `BinanceClient.get_klines` para reconstruir ejemplos
  históricos de entrenamiento. Ambos clientes siguen construidos
  exclusivamente sobre `ReadOnlyHttpClient` (no se introdujo ningún wrapper
  HTTP nuevo), así que no existe ninguna ruta nueva capaz de escribir — pero
  el escaneo automático de esta auditoría antes solo cubría
  `backend/app/`, no `backend/scripts/`. **Esto era una brecha real,
  corregida en esta fase**: `backend/tests/test_read_only_guard.py` ahora
  escanea tanto `app/` como `scripts/` (`BACKEND_SCAN_DIRS`).
- **Fase 8** también agrega `champion_model.py` (`joblib.load` sobre un
  artefacto de modelo local — sin E/S de red) y `scripts/rollback_model.py`
  (solo base de datos, sin E/S de red).
- **Fases 9-10**: `DriftDetectionService` y los nuevos middlewares de
  seguridad (`app/security/http_middleware.py`) operan únicamente sobre
  datos ya persistidos o sobre las propias solicitudes entrantes a la API —
  ninguna llamada HTTP externa nueva.

## Método

- Automático: `backend/tests/test_read_only_guard.py`, ejecutado con
  `make audit-read-only`.
  - `ReadOnlyHttpClient` y `ReadOnlyWebSocketClient` lanzan
    `ReadOnlyViolationError` ante verbos/métodos de escritura
    (`post`/`put`/`patch`/`delete`/`request`/`stream`/`send`/`send_text`/`send_bytes`).
  - Busca en todos los archivos `.py` bajo `backend/app/` **y
    `backend/scripts/`** (ampliado en la fase 10) verbos de escritura HTTP
    (`.post(`, `.put(`, `.patch(`, `.delete(`) cerca de una referencia a un
    dominio de Kalshi/Binance, y llamadas `ws*.send(` en cualquiera de los
    dos árboles.
  - Verifica que `KalshiClient` no defina ningún método con "orderbook" en su
    nombre (ese endpoint exige autenticación — ver abajo).
- Manual: lectura completa de todos los archivos bajo `backend/app/clients/`,
  `backend/app/security/`, `backend/app/ml/` y `backend/scripts/` al momento
  de esta auditoría.

## Archivos revisados

Todos los archivos bajo `backend/app/` y `backend/scripts/` en la fase 10,
con atención particular a `app/clients/kalshi_client.py`,
`app/clients/kalshi_mapper.py`, `app/clients/binance_client.py`,
`app/clients/binance_orderbook.py`, `app/security/readonly_http_client.py`,
`app/security/readonly_websocket_client.py`,
`app/services/outcome_resolver.py`, `app/ml/dataset.py`,
`app/ml/champion_model.py`, `scripts/train_model.py` y
`scripts/rollback_model.py`.

## Dominios externos referenciados

- `external-api.kalshi.com` (REST, solo endpoints públicos: `/markets`,
  `/markets/{ticker}`, `/events`, `/series/{s}/markets/{t}/candlesticks`).
- `api.binance.com` (REST: `/api/v3/ticker/bookTicker`, `/api/v3/depth`,
  `/api/v3/klines`).
- `stream.binance.com:9443` (WebSocket, solo suscripción y recepción — URL de
  stream único, nunca envía un mensaje de suscripción).

Los endpoints autenticados de Kalshi (`GET /markets/{ticker}/orderbook`, y
todos los canales de WebSocket) nunca se llaman en ninguna parte del código,
incluido el pipeline de entrenamiento de la fase 8. Verificado tanto por las
pruebas automáticas de grep/existencia de métodos como por revisión manual.

## Métodos HTTP/WS presentes

- API interna (`app/api/health.py`, `markets.py`, `decisions.py`): solo
  `GET`, reforzado por `CORSMiddleware(allow_methods=["GET"])` en
  `app/main.py`.
- Cliente de Kalshi: solo `GET`, todos los métodos confirmados públicos
  (`security: []` en el propio esquema OpenAPI de Kalshi, verificado el
  2026-07-22).
- Cliente de Binance: solo `GET`.
- WebSocket de Binance: solo recepción (`ReadOnlyWebSocketClient` nunca
  envía un mensaje; la URL de stream crudo empieza a emitir en cuanto se
  conecta).
- `scripts/train_model.py` / `app/ml/dataset.py`: solo `GET`, a través de los
  mismos `KalshiClient`/`BinanceClient` que usa el sistema en vivo — sin una
  ruta HTTP separada y sin auditar.

## Rutas expuestas

`GET /api/v1/health`, `/readiness`, `/system/status`, `/markets`,
`/markets/{market_id}`, `/markets/{market_id}/presentation`,
`/decisions/latest`, `/decisions/history`, `/decisions/metrics`. No existen
rutas de escritura. No existen rutas relacionadas con trading. Ver
`docs/SEGURIDAD.md` para la revisión completa de seguridad (sección 41) de
esta superficie (CORS, encabezados de seguridad, límite de tamaño de
solicitudes, etc.).

## Resultado

**APROBADA** — no hay código de ejecución de órdenes, no hay verbos de
escritura contra dominios externos (ahora verificado en `app/` y en
`scripts/`), no hay llamadas `send` de WebSocket, no hay acceso a cuentas
privadas, no hay credenciales de trading en la configuración, y no se usan
los endpoints autenticados de libro de órdenes o WebSocket de Kalshi. Esta es
la regeneración final de este proyecto (fase 10); cualquier fase futura que
agregue un nuevo directorio de código al backend debería ampliar
`BACKEND_SCAN_DIRS` en `test_read_only_guard.py`.

## Excepciones justificadas

Ninguna. La omisión deliberada del endpoint de libro de órdenes de Kalshi
está documentada en `docs/DECISIONES_ARQUITECTONICAS.md` (D7) y
`docs/FUENTES_DE_DATOS.md`.
