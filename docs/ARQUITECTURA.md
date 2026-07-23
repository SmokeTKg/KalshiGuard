# Arquitectura (estado al final de la fase 9)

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

## Variables (`backend/app/features/`, fase 5)

- Siete módulos puros (sin acceso a base de datos): `price_series.py` (serie de precios común + `ensure_no_future_data`, la segunda barrera contra fuga temporal), `bitcoin_price_features.py`, `orderbook_features.py`, `wall_pressure_baseline.py`, `kalshi_features.py`, `cross_features.py`, y `feature_vector_builder.py` como único punto de orquestación.
- `cross_features.compute_base_exceedance_probability` calcula una probabilidad de referencia (paseo aleatorio log-normal sin deriva, calibrado con la volatilidad observada) usando `statistics.NormalDist` de la librería estándar — no se agregó ninguna dependencia nueva para esto.
- Tabla `feature_vectors` (sección 14.8) y `FeatureVectorRepository`, migración `8a64c0be0556`.
- Se cerró un vacío real detectado de la fase 4: no existía ninguna tarea que pidiera velas de Binance (el modelo y el cliente ya existían, pero nada los conectaba). Se agregó `BinanceIngestionService.refresh_candles`, la tarea periódica `binance_candles`, y `BinanceRepository.record_candle` se volvió idempotente (antes creaba una fila nueva en cada sondeo).
- **Dos bugs reales de concurrencia** encontrados ejecutando el proceso completo en vivo contra producción (no en pruebas unitarias, que usan mocks): (1) el `misfire_grace_time` por defecto de APScheduler (1s) hacía que `market_discovery`/`kalshi_snapshots` (cada 60s) nunca llegaran a ejecutarse en ningún ciclo observado; (2) `kalshi_snapshots` mantenía una única transacción de escritura de SQLite abierta durante ~200 llamadas de red secuenciales, bloqueando a `binance_tick`. Ambos corregidos en `app/workers/scheduler.py` e `ingestion_jobs.py` respectivamente, con pruebas de regresión. Ver `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 5, para el detalle completo.
- 93 pruebas nuevas (196 en total): cada función matemática verificada con valores calculados a mano, más una prueba de integración de `build_feature_vector` con datos realistas, y una verificación manual adicional con datos reales leídos de la base de datos poblada por la ingesta en vivo.
- **Tercer bug real de concurrencia/persistencia** encontrado por esa misma verificación: SQLite no conserva `tzinfo` en columnas `DateTime(timezone=True)`, lo que rompía cualquier comparación entre un timestamp leído de la base de datos y uno "aware" recién creado. Corregido de raíz con `app/models/types.py::UTCDateTime` (un `TypeDecorator` que normaliza a UTC en ambos sentidos), aplicado a los ocho modelos existentes, sin requerir migración.

## Decisión, riesgo y presentación (`backend/app/services/`, `presentation/`, `api/markets.py`, `api/decisions.py`, fase 6)

- `ProbabilityService` + `NoChampionModel` (sección 29): sin ningún modelo entrenado todavía (fase 8), `NoChampionModel.predict` siempre devuelve `None`; `ProbabilityService.assess` lo traduce en `available=False` con el motivo `NO_CHAMPION_MODEL`, nunca en una probabilidad simulada.
- `MarketProbabilityService` (sección 27) y `compute_edge`: probabilidad de mercado a partir del punto medio de Kalshi, coste efectivo conservador (`yes_ask`/`no_ask`, no el punto medio), y la fórmula de ventaja de la sección 27; marca profundidad baja o diferencial amplio como no confiable.
- `RiskAssessmentService` (sección 24): `ALTO`/`MEDIO`/`BAJO` combinando compatibilidad, calidad de datos, cercanía al cierre, régimen de volatilidad, incertidumbre y desacuerdo modelo-mercado.
- `DecisionEngine` (sección 29): cadena pseudológica ordenada de retornos tempranos — compatibilidad → mercado abierto → calidad de datos → modelo disponible → riesgo → incertidumbre → fiabilidad del precio de mercado → ventaja suficiente → traducción a dirección/lado.
- `DecisionOrchestrator`: la única pieza que reconstruye un `NormalizedMarket` desde una fila de `Market` persistida (recalcula `favorable_direction_yes/no` con `domain/direction_translation.py::compute_favorable_directions` en vez de guardarlos, para que nunca puedan desincronizarse), y une variables + calidad + probabilidad + riesgo + motor de decisión en `run_for_market`, persistiendo un `DecisionRecord` inmutable por cada ejecución. La tarea periódica `decision_cycle` la ejecuta para cada mercado abierto y compatible.
- `models/decision_record.py` + `repositories/decision_record_repository.py` (tabla `decision_records`, migración `0c50983d4cb8`): solo inserción; `attach_resolution` (reservado para la fase 7) es la única excepción, y solo toca los campos de resolución, nunca la predicción original.
- `presentation/decision_presentation_service.py` + `presentation/reason_texts.py`: la única frontera de seguridad que produce el contrato JSON exacto de la sección 32 — todo en español, redondeado (sección 55), máximo 3 razones, sin fugar nombres de features ni información de campeón/retador.
- `api/markets.py` / `api/decisions.py`: `GET /markets`, `GET /markets/{id}`, `GET /markets/{id}/presentation`, `GET /decisions/latest`, `GET /decisions/history`; sin `market_id` explícito, seleccionan automáticamente el primer mercado abierto y compatible (simplificación deliberada frente al scoring de prioridad de la sección 53).
- Frontend: `PaginaPrincipal.tsx` consume `useDecisionPresentation` (refresco cada 15s) y muestra resultado, probabilidad, ventaja, riesgo y calidad de datos, con divulgación progresiva de las razones tras el botón "Ver por qué" (sección 37).
- **Bug real de severidad alta, encontrado solo por verificación en vivo contra producción** (los datos sintéticos de las pruebas usan el mismo timestamp para "proveedor" y "recibido", así que nunca lo habrían revelado): `DecisionOrchestrator` medía la frescura de Kalshi con `provider_timestamp` (el `updated_time` de Kalshi — cuándo cambió el **precio**) en vez de `received_timestamp` (cuándo lo obtuvimos nosotros). Como la mayoría de los mercados de rango de BTC no reprecian cada 30 segundos, esto marcaba `STALE_DATA` de forma permanente en casi todos los mercados sanos, forzando el 100 % de las decisiones a `FALTAN DATOS` sin importar cuántos ciclos de ingesta pasaran. Corregido usando `received_timestamp`; verificado en vivo que tras la corrección aparecen los resultados `VALIDACIÓN EN CURSO` esperados. Ver `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 6.
- **Segundo bug real, misma verificación**: `/system/status` seguía siendo el stub de la fase 1 (siempre `False`/`False`/`False`). Corregido conectándolo a `MarketSnapshotRepository.latest_received_timestamp()` y `BinanceRepository.latest_tick()` reales.

## Resolución y evaluación (`backend/app/services/outcome_resolver.py`, `evaluation_metrics_service.py`, `domain/outcome_classification.py`, fase 7)

- `OutcomeResolver`: busca mercados con `close_time` pasado que aún tienen `DecisionRecord` sin resolver (`MarketRepository.list_closed_with_unresolved_decisions`, filtrado por `close_time`, deliberadamente **no** por `Market.status` — ver la nota de diseño en `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 7: `MarketDiscoveryService` solo descubre mercados `status="open"`, así que `Market.status` nunca transiciona a `CLOSED`/`RESOLVED` para un mercado ya guardado). Consulta únicamente `KalshiClient.get_market` — nunca Binance (prohibido explícitamente por la sección 31) — y solo acepta un resultado cuando `status == "finalized"` y `result` es `"yes"`/`"no"`.
- `classify_resolution` (función pura): deriva `PENDING`/`HIT`/`MISS`/`ABSTENTION` comparando `favored_side` (SÍ/NO) contra `official_outcome` (SÍ/NO) — nunca `direction`, porque Kalshi liquida en esos términos. Persistido en `decision_records.resolution_status` (migración `703bdfe23178`) con valor por defecto `PENDING`, para que filtrar por estado sea un `WHERE` indexado.
- `EvaluationMetricsService`: tamaño de muestra, aciertos/incorrectas/abstenciones, precisión de señales, tasa de abstención y cobertura — todos calculables hoy. Brier score, pérdida logarítmica y error de calibración están implementados y probados con datos sintéticos, pero devuelven `None` sobre datos reales hasta que exista un modelo real (fase 8): `NoChampionModel` nunca produce una `probability_estimated`.
- `GET /decisions/history` (ampliado) y `GET /decisions/metrics` (nuevo): historial entre todos los mercados con filtros (mercado, estado, fecha) y paginación; métricas siempre acompañadas de su tamaño de muestra.
- Nueva tarea periódica `outcome_resolution` (`OUTCOME_RESOLUTION_SECONDS`).
- Frontend: `PaginaHistorial.tsx` — tabla filtrable con divulgación neutral (sin celebrar aciertos ni esconder errores, sección 38), navegación simple "Inicio"/"Historial" sin librería de enrutado.

## Modelos (`backend/app/ml/`, `backend/scripts/train_model.py`, fase 8)

- `DatasetBuilder`: reconstruye ejemplos de entrenamiento reales a partir de mercados de KXBTC ya liquidados (Kalshi) + velas históricas (Kalshi y Binance) — sin usar la base de datos operativa, reutilizando el mismo `MarketDirectionInterpreter` y `build_feature_vector` que el sistema en vivo. Filtra por banda de probabilidad (`probability_band`) para entrenar sobre la misma población que `DecisionEngine` consideraría en producción, no sobre mercados ya obvios — ver `docs/VALIDACION_MODELOS.md` para el hallazgo real que motivó esto.
- `feature_keys.py::TRAINABLE_FEATURE_KEYS`: el subconjunto de `FeatureVector` reconstruible tanto en vivo como históricamente (excluye variables derivadas de un libro de órdenes, que ningún proveedor expone históricamente por API pública).
- `walk_forward.py`, `baselines.py`, `training_service.py`: validación temporal walk-forward (sección 23), entrenamiento de una regresión logística calibrada (sección 21.1) y un `HistGradientBoostingClassifier` retador (sección 21.2), y `decide_promotion` (sección 24).
- `app/domain/probability_metrics.py`: Brier score, pérdida logarítmica y error de calibración como funciones puras, compartidas entre `EvaluationMetricsService` (fase 7) y el pipeline de entrenamiento.
- `champion_model.py::load_champion_model` + `ChampionRegistryModel`: la implementación real de `ChampionModelPort` — carga el artefacto del campeón vigente del registro una sola vez antes de construir `DecisionOrchestrator`; sin campeón, sigue devolviendo `NoChampionModel()`.
- Nuevas tablas `training_runs` (sección 14.12) y `trained_models` (registro campeón/retador, sección 24) — ningún modelo se borra nunca, solo se retira.
- `scripts/train_model.py`: CLI de entrenamiento controlado, deliberadamente fuera del planificador de tareas periódicas — cuándo reentrenar es una decisión de la fase 9.

## Deriva y operación (`backend/app/services/drift_detection_service.py`, `models/drift_event.py`, `scripts/rollback_model.py`, fase 9)

- `DriftDetectionService`: observa cuatro señales honestas de deriva (sección 25) — calibración reciente frente al Brier de entrenamiento del campeón, tasa de abstención reciente vs. base, calidad de datos insuficiente reciente vs. base, y frecuencia de mercados abiertos vs. un mínimo esperado. Cada comparación exige una muestra mínima en ambas ventanas antes de arriesgar una severidad — ver `docs/DERIVA_Y_OPERACION.md` para las señales que deliberadamente no se implementaron todavía.
- Nuevo enum `DriftSeverity` y tabla `drift_events` (registro de auditoría de cada señal detectada).
- Integrado en la cadena de decisión ya existente, sin ramas nuevas: `RiskFactors` incluye `drift_severity`; `RiskAssessmentService` mapea deriva `SEVERE` a riesgo `ALTO` (bloquea la señal, reutilizando la regla ya existente) y `MINOR` a riesgo `MEDIO`. Calculada una sola vez por ciclo de decisión, igual que el campeón vigente.
- `decide_promotion` (fase 8) rechaza cualquier candidato ante deriva `SEVERE`. `scripts/rollback_model.py`: expone la reversión inmediata ya existente (`ModelRegistryRepository.rollback_to`, fase 8) como comando manual.
- `GET /system/status` incluye un nuevo campo `deriva`, mostrado en el frontend.

## Lo que deliberadamente no existe todavía

- Distribución de variables, volatilidad, liquidez, diferenciales, dispersión entre modelos y latencia como señales de deriva formales (sección 25) — requerirían una serie histórica propia que hoy no se persiste.
- Una política automática de "cuándo reentrenar": `scripts/train_model.py` muestra la deriva actual, pero decidir reentrenar sigue siendo una decisión humana.
- Desglose de métricas por régimen de volatilidad y por liquidez en la validación walk-forward (sección 23): implementado por tipo de evento y por horizonte, no todavía por esos dos segmentos adicionales.
- Variables de flujo de Binance (sección 16.4: requieren el stream de operaciones agregadas, no implementado) y profundidad multinivel de Kalshi (limitación de autenticación, ver `docs/LIMITACIONES.md`).
- Retraso aparente entre proveedores y sensibilidad de Kalshi al subyacente (sección 19): requerirían una regresión de correlación cruzada entre series independientes; no se aproximaron de forma poco confiable.
- Un cliente WebSocket de Binance conectado de forma continua dentro del proceso de ingesta: `subscribe_diff_depth` (fase 3) existe y está probado, pero el ciclo periódico actual resincroniza por REST cada `BINANCE_ORDERBOOK_REFRESH_SECONDS` en vez de mantener una conexión persistente. Es una simplificación deliberada — ver `docs/RECUPERACION.md` — que podría mejorarse en una fase posterior si la latencia de segundos resulta insuficiente para las variables de la fase 5.

## Verificado vs. no verificado

| Componente | Estado |
|---|---|
| Backend arranca y responde | Verificado localmente (`uvicorn`, curl) |
| Frontend arranca y consume el backend | Verificado localmente (build + servidor de desarrollo + inspección de red del navegador) |
| Alembic genera y aplica migraciones | Verificado localmente (SQLite) |
| Docker / docker-compose | No verificado — Docker no está disponible en este entorno de desarrollo |
| Conexión real a Kalshi o Binance | No aplica todavía (fase 3) |
