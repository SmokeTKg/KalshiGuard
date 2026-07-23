# Arquitectura (estado al final de la fase 1)

Este documento describe únicamente lo que existe en el código hoy. Se ampliará al final de cada fase; no anticipa componentes que todavía no se han escrito.

## Vista general

```text
frontend (React + TS + Vite)  --GET-->  backend (FastAPI)  --GET-->  [Kalshi, Binance]  (fase 3, todavía no implementado)
                                              |
                                              v
                                    SQLAlchemy 2 async + Alembic
                                    (SQLite local / PostgreSQL vía Docker)
```

## Backend (`backend/app/`)

- `main.py`: aplicación FastAPI, CORS restringido a `GET`, middleware de `correlation_id`, manejador global de excepciones que nunca expone trazas al cliente.
- `config.py`: configuración tipada (`pydantic-settings`), validada al iniciar el proceso (falla rápido con mensaje claro si un valor es inválido).
- `logging_config.py`: registro estructurado en JSON vía `structlog`.
- `api/health.py`: `/health`, `/readiness` (comprueba conectividad real con la base de datos), `/system/status` (estado comprensible, sin secretos).
- `domain/enums.py`: el conjunto cerrado de estados operativos y demás enumeraciones internas, siempre en inglés a nivel de código.
- `presentation/spanish_dictionary.py`: única fuente de verdad para textos visibles en español; ningún otro módulo debe construir strings de usuario fuera de aquí.
- `models/base.py`: base declarativa de SQLAlchemy 2 y fábrica de sesiones async. Sin tablas de dominio todavía — llegan en la fase 4 junto con los repositorios que las usan.
- `security/readonly_http_client.py`: único punto permitido para hablar por HTTP con proveedores externos; no expone métodos de escritura.
- `migrations/`: Alembic configurado y verificado (genera y aplica una migración vacía correctamente); el primer esquema real se agrega en la fase 4.

## Frontend (`frontend/src/`)

- `app/App.tsx`: raíz de la aplicación, provee `QueryClientProvider`.
- `pages/PaginaPrincipal.tsx`: única página hasta ahora; consume `/system/status` vía `useEstadoSistema` y muestra el aviso de riesgo.
- `content/textos.ts`: diccionario central de textos en español, equivalente en el frontend al `spanish_dictionary.py` del backend.
- `services/apiClient.ts`: cliente HTTP mínimo (`fetch`, solo `GET`) hacia la API interna.
- `types/estadoSistema.ts`: tipo compartido con la forma exacta de `/system/status`.

## Dominio (`backend/app/domain/`, fase 2)

- `entities.py`: `RawMarketInput` (metadatos crudos de un mercado, independientes del proveedor) y `NormalizedMarket` (representación semántica normalizada, sección 7).
- `market_direction_interpreter.py`: `MarketDirectionInterpreter`, que convierte lo primero en lo segundo. Prioriza umbrales estructurados sobre heurísticas de texto; nunca decide una dirección a partir de palabras sueltas. Ver `docs/INTERPRETACION_DE_MERCADOS.md`.
- `direction_translation.py`: traduce una dirección esperada de Bitcoin (SUBE/BAJA) al lado favorecido de un mercado (SÍ/NO/ninguno), como función pura basada en el tipo de evento y el comparador.
- 24 pruebas cubriendo múltiples formulaciones de mercado (umbral simple, rango, toque de nivel, cambio porcentual, métricas no direccionales, activos no-Bitcoin, señales contradictorias, datos estructurados).

## Clientes de datos (`backend/app/clients/`, fase 3)

- `kalshi_client.py`: `KalshiClient`, envoltorio de solo lectura sobre `GET /markets`, `GET /markets/{ticker}`, `GET /events` y `GET /series/{s}/markets/{t}/candlesticks` — todos públicos. Deliberadamente sin método de libro de órdenes (ver `docs/FUENTES_DE_DATOS.md` y decisión D7).
- `kalshi_mapper.py`: traduce la forma real de un mercado de Kalshi a `RawMarketInput` (fase 2), priorizando `strike_type`/`floor_strike`/`cap_strike` sobre el texto.
- `binance_client.py`: `BinanceClient`, envoltorio de solo lectura sobre `GET /api/v3/ticker/bookTicker`, `/api/v3/depth`, `/api/v3/klines`.
- `binance_orderbook.py`: `LocalOrderBook` reconstruye el libro de órdenes de Binance siguiendo el procedimiento oficial de sincronización (instantánea + diferencias, validación de continuidad, detección de huecos, resincronización); `subscribe_diff_depth` se suscribe al stream público sin enviar nunca un mensaje de escritura.
- `app/security/readonly_websocket_client.py`: capa WebSocket que solo puede recibir (sección 4.1), análoga a `ReadOnlyHttpClient`.
- 34 pruebas nuevas (69 en total): clientes HTTP contra `httpx.MockTransport` con una captura real de Kalshi, sincronización del libro de Binance con eventos sintéticos y con la forma real de payload, guarda WebSocket de solo lectura, y una prueba end-to-end que interpreta un mercado real de Kalshi con `MarketDirectionInterpreter`.
- Verificado además, manualmente y una sola vez, contra producción real (no solo con mocks): `KalshiClient` descargó mercados reales de `KXBTC` y los interpretó correctamente; `BinanceClient` obtuvo el bid/ask real y una instantánea real del libro de BTCUSDT. Ver `docs/FUENTES_DE_DATOS.md`.

## Persistencia e ingesta (`backend/app/models/`, `repositories/`, `ingestion/`, `workers/`, fase 4)

- Modelos SQLAlchemy 2 (sección 14): `Market`, `MarketSnapshot`, `BinanceTick`, `BinanceOrderbookSnapshot`/`BinanceOrderbookLevel`, `Candle`, `DataQualityEvent`, `AuditEvent`. No existe una tabla `kalshi_orderbook_levels`: es una omisión deliberada (no hay libro de órdenes de Kalshi disponible sin autenticación, ver `docs/LIMITACIONES.md`).
- Repositorios (`repositories/`): CRUD/upsert idempotente sobre esas tablas. `MarketRepository.upsert` usa `external_ticker` como clave natural; `MarketSnapshotRepository.record` usa un hash de contenido para no duplicar observaciones idénticas.
- `DataQualityService` (sección 15): evalúa antigüedad, libros cruzados, profundidad insuficiente, diferencial amplio, huecos de secuencia y desalineación temporal entre proveedores; produce `BUENA`/`ACEPTABLE`/`INSUFICIENTE`.
- Servicios de ingesta (`ingestion/`): `MarketDiscoveryService` (Kalshi → dominio → repositorio), `KalshiSnapshotService` (cotizaciones), `BinanceIngestionService` (ticks + ciclo de sincronización del libro local, incluida la resincronización tras un hueco).
- `workers/ingestion_jobs.py` + `workers/scheduler.py`: cuatro tareas periódicas (APScheduler, `max_instances=1`) que abren su propia sesión de base de datos, nunca bloquean la API, y registran cada ejecución (éxito o fallo) en `AuditEvent`. Se pueden desactivar con `ENABLE_BACKGROUND_JOBS=false`.
- **Verificado en vivo contra producción real**: se ejecutó el backend completo (`uvicorn`) con el planificador activo durante varios minutos; se confirmó en la base de datos SQLite que se persistieron ticks reales de Binance, instantáneas reales del libro de órdenes (estado `SYNCHRONIZED`) y eventos de auditoría reales — no simulados. Ver `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 4.
- 34 pruebas nuevas (103 en total): repositorios contra SQLite en memoria, `DataQualityService` con las reglas de la sección 15, servicios de ingesta contra `httpx.MockTransport` con la captura real de Kalshi, y el registro de auditoría de `IngestionJobs`.

## Lo que deliberadamente no existe todavía

- Cualquier variable, modelo, calibración o motor de decisión (fases 5 a 9).
- Un cliente WebSocket de Binance conectado de forma continua dentro del proceso de ingesta: `subscribe_diff_depth` (fase 3) existe y está probado, pero el ciclo periódico actual resincroniza por REST cada `BINANCE_ORDERBOOK_REFRESH_SECONDS` en vez de mantener una conexión persistente. Es una simplificación deliberada — ver `docs/RECUPERACION.md` — que podría mejorarse en una fase posterior si la latencia de segundos resulta insuficiente para las variables de la fase 5.

## Verificado vs. no verificado

| Componente | Estado |
|---|---|
| Backend arranca y responde | Verificado localmente (`uvicorn`, curl) |
| Frontend arranca y consume el backend | Verificado localmente (build + servidor de desarrollo + inspección de red del navegador) |
| Alembic genera y aplica migraciones | Verificado localmente (SQLite) |
| Docker / docker-compose | No verificado — Docker no está disponible en este entorno de desarrollo |
| Conexión real a Kalshi o Binance | No aplica todavía (fase 3) |
