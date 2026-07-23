# Plan de implementación — KalshiGuard

Estado del repositorio al iniciar: vacío (sin archivos previos). Este documento se actualizará al final de cada fase con lo realmente completado, lo pendiente y las decisiones tomadas.

## 0. Alcance y advertencia de tamaño

Esta especificación (el "megaprompt") describe un sistema completo de grado producción: ingesta en tiempo real de dos proveedores externos, un intérprete semántico de reglas de mercado, un pipeline de features con más de 60 variables, modelos calibrados con validación walk-forward, un registro campeón/retador, detección de deriva, un servicio de presentación que aísla toda la lógica del frontend, una interfaz 100% en español con pruebas de idioma y de solo-lectura, Docker, CI, y ~25 documentos.

Esto no es construible de forma completa y verificada en una sola sesión. Se construye por fases, en el orden indicado en la sección 68 del megaprompt, y cada fase deja el repositorio en un estado ejecutable y probado antes de avanzar. No se simulan integraciones reales: cuando una fase depende de una API externa no verificada todavía, el estado se marca explícitamente como "implementado, no verificado contra producción" en vez de afirmarse como funcional.

## 1. Decisiones arquitectónicas iniciales

| Decisión | Elección | Motivo |
|---|---|---|
| Backend | Python 3.12 + FastAPI + Uvicorn | Disponible en el entorno (3.12.10 verificado). Async nativo para clientes HTTP/WS. |
| ORM | SQLAlchemy 2 (async) + Alembic | Migraciones versionadas, tipado moderno. |
| Base de datos | SQLite por defecto en desarrollo local, PostgreSQL vía Docker Compose para uso continuo | Cumple sección 50 ("no depender obligatoriamente de un proveedor de pago"), permite arrancar sin Docker. |
| Frontend | React + TypeScript estricto + Vite | Node 24 / npm 11 verificados en el entorno. |
| Estado de servidor en frontend | TanStack Query | Estándar para polling/cache de la API interna. |
| Empaquetado backend | `backend/pyproject.toml` (no en la raíz) | Cada subproyecto es autocontenido; se documenta como desviación permitida por la sección 11 ("puedes mejorar la estructura si existe justificación clara"). |
| Empaquetado frontend | `frontend/package.json` (no en la raíz) | Igual razón. |
| Gestor de tareas periódicas | APScheduler embebido en un proceso worker separado | Suficiente para el volumen esperado; evita la complejidad operativa de Celery/Redis en una app de un solo usuario. Reevaluar si el volumen lo exige. |
| Licencia | MIT | Proyecto personal, sin dependencias de licencia impuestas por el usuario. |
| Idioma del código | Identificadores técnicos en inglés, textos de usuario en español vía diccionario central (sección 34). | Mantenibilidad sin filtrar inglés a la interfaz. |

## 2. Aclaración sobre credenciales

Kalshi expone endpoints públicos de solo lectura (mercados, libro de órdenes, velas) sin necesidad de una cuenta autenticada para los datos de mercado agregados; esto se verificará contra la documentación oficial vigente antes de implementar `clients/kalshi_client.py` (fase 3) y se documentará la fecha de verificación en `docs/FUENTES_DE_DATOS.md`. Si en la verificación resultara que un endpoint necesario exige autenticación, se usará únicamente una clave de API de **solo lectura** proporcionada por el usuario a través de variables de entorno — nunca una clave de ejecución de órdenes — y se documentará explícitamente. No se solicitará ni se manejará ninguna clave privada de trading.

## 3. Fases (sección 68 del megaprompt)

Cada fase termina con: verificación ejecutable, actualización de este documento, y un resumen en la conversación.

- [x] **Fase 0** — Inspección y plan. *(este documento)*
- [x] **Fase 1** — Base del monorepositorio: backend/frontend arrancables, configuración tipada, Docker, base de datos, migraciones, calidad de código, CI mínimo.
- [x] **Fase 2** — Dominio: entidades, estados, tipos, `MarketDirectionInterpreter`, reglas direccionales, pruebas.
- [x] **Fase 3** — Clientes de datos: Kalshi, Binance, reconexión, validación, guardas de solo-lectura, pruebas.
- [x] **Fase 4** — Persistencia e ingesta: repositorios, servicios, tareas periódicas, calidad de datos, recuperación, índices.
- [x] **Fase 5** — Variables: Bitcoin, Kalshi, cruzadas, paredes, versionado, prevención de fuga.
- [ ] **Fase 6** — Decisión inicial segura: estado de validación, probabilidad de mercado, riesgo, presentación, registro inmutable, interfaz operativa.
- [ ] **Fase 7** — Resultados y evaluación: resolución oficial, etiquetas, métricas, informes, historial.
- [ ] **Fase 8** — Modelos: datasets, walk-forward, baselines, regresión logística calibrada, retadores, registro campeón/retador.
- [ ] **Fase 9** — Deriva y operación: monitoreo, reentrenamiento controlado, reversión, estado del sistema.
- [ ] **Fase 10** — Auditoría final: pruebas, seguridad, español, solo-lectura, documentación, Docker, informe final.

## 4. Riesgos identificados

- **Disponibilidad real de mercados de Bitcoin en Kalshi**: el catálogo de mercados activos cambia con el tiempo; el descubrimiento debe tolerar cero mercados compatibles sin fallar (sección 52).
- **Continuidad del libro de Binance**: la reconstrucción del order book vía snapshot + eventos incrementales requiere manejo correcto de números de secuencia (sección 9.2); se implementará con pruebas de huecos y resincronización antes de confiar en él para variables.
- **Ausencia de modelo entrenado al inicio**: no hay mercados resueltos el día 1, por lo que el sistema mostrará `VALIDACIÓN EN CURSO` de forma legítima hasta acumular observaciones (sección 51). Esto es un resultado correcto, no un defecto.
- **Docker no disponible en este entorno de desarrollo**: se escriben `Dockerfile`/`docker-compose.yml` pero se validan solo mediante inspección y `docker compose config` si hay Docker disponible más adelante; se documentará como "no verificado" hasta confirmarse.
- **Tamaño del alcance**: 60+ variables, 25 documentos y un pipeline de ML completo exceden lo razonable para una sola sesión continua; se prioriza el orden de la sección 70 (seguridad > solo-lectura > veracidad > no señales engañosas > integridad temporal > interpretación correcta > calidad de datos > claridad > mantenibilidad > rendimiento > apariencia).

## 5. Registro de progreso

### Fase 1 — completada

Construido y verificado localmente:

- Backend FastAPI ejecutable con `/api/v1/health`, `/api/v1/readiness`, `/api/v1/system/status`; configuración tipada validada al inicio; registro estructurado; SQLAlchemy 2 async + Alembic (verificado: genera y aplica una migración vacía contra SQLite).
- `ReadOnlyHttpClient` y su prueba de auditoría de solo lectura (verbos de escritura ausentes en toda `backend/app/`).
- Diccionario central de textos en español (backend) y enums de dominio en inglés para los seis estados operativos.
- Frontend React + TypeScript + Vite + TanStack Query, página principal en español, probada con Vitest + Testing Library.
- **Verificación de integración real**: se levantaron backend (`uvicorn`, puerto 8000) y frontend (`vite`, puerto 5173) simultáneamente y se confirmó en el navegador que el frontend obtiene `/api/v1/system/status` del backend (petición `GET` 200, sin errores de consola, CORS correcto) y renderiza el estado real (no simulado) junto con el aviso de riesgo.
- Calidad de código: `ruff check` y `mypy app` sin errores; `tsc -b --noEmit` sin errores; 11 pruebas de backend y 2 de frontend en verde.
- Docker Compose y Dockerfiles escritos y revisados por inspección; **no verificados** porque Docker no está disponible en este entorno de desarrollo — pendiente de verificación en un entorno con Docker.
- Documentación: `README.md`, `README_ES.md`, `docs/ARQUITECTURA.md`, `docs/DECISIONES_ARQUITECTONICAS.md`, `docs/PRIVACIDAD.md`, `READ_ONLY_AUDIT.md`, `docs/AUDITORIA_SOLO_LECTURA.md`, `CHANGELOG.md`.

No construido todavía (por diseño, no por omisión): cualquier tabla de dominio real, `MarketDirectionInterpreter`, clientes de Kalshi/Binance, variables, modelos, motor de decisión. Estas llegan en las fases 2 a 9 según el orden de la sección 68 del megaprompt.

Repositorio git inicializado localmente; commit de la fase 1 creado a solicitud explícita del usuario.

### Fase 2 — completada

Construido y verificado localmente:

- `RawMarketInput` / `NormalizedMarket` (`app/domain/entities.py`): la representación cruda y la normalizada de la sección 7.
- `MarketDirectionInterpreter` (`app/domain/market_direction_interpreter.py`): prioriza umbrales estructurados sobre heurísticas de texto; reconoce ocho tipos de evento (`PRICE_ABOVE/BELOW_THRESHOLD_AT_CLOSE`, `PRICE_WITHIN_RANGE`, `TOUCH_LEVEL_BEFORE_DATE`, `FAIL_TO_TOUCH_LEVEL`, `DAILY_OR_INTRADAY_CLOSE`, `PERCENTAGE_CHANGE`, `NON_DIRECTIONAL`, `UNKNOWN_FORMAT`); nunca decide una dirección a partir de palabras sueltas del título; declara `MERCADO NO COMPATIBLE` ante activos que no son Bitcoin, métricas no direccionales (volumen, tasa de hash, etc.), señales contradictorias o formatos no reconocidos.
- `translate_direction_to_side` (`app/domain/direction_translation.py`): traducción pura dirección→lado (sección 8); devuelve `None` explícitamente para mercados de rango o de trayectoria (toque de nivel), nunca adivina.
- 24 pruebas nuevas cubriendo formulaciones múltiples (umbral simple arriba/abajo, rango, toque de nivel, fallo de toque, cambio porcentual, cierre diario con pista explícita, restatement consistente vs. señales contradictorias, prioridad de datos estructurados, cálculo de horizonte, tabla de traducción completa). Total: 35 pruebas de backend en verde.
- Durante la construcción se encontraron y corrigieron dos errores reales de expresión regular: (1) cuantificadores `{0,20}` codiciosos que consumían el número antes de que el grupo de captura pudiera leerlo (devolvía `0` en vez del umbral real); (2) el patrón de "fail to touch" no reconocía la forma verbal "reaches" por exigir un límite de palabra inmediatamente después de "reach". Ambos se detectaron porque las pruebas fallaron con valores concretos, no simulados.
- `docs/INTERPRETACION_DE_MERCADOS.md` y `docs/GLOSARIO.md` (nuevo), `docs/ARQUITECTURA.md` ampliado.
- ruff, mypy y pytest en verde.

No construido todavía: nada de esto se expone todavía por la API (no hay cliente de Kalshi que entregue `RawMarketInput` real — eso es la fase 3), así que el intérprete existe y está probado pero aislado del resto de la aplicación hasta la fase 4 (persistencia) y fase 6 (presentación).

### Fase 3 — completada

Construido y verificado, incluyendo contra producción real:

- `KalshiClient`: `GET /markets`, `/markets/{ticker}`, `/events`, `/series/{s}/markets/{t}/candlesticks` — los cuatro públicos, verificados contra `docs.kalshi.com` el 2026-07-22. **Decisión importante**: `GET /markets/{ticker}/orderbook` y toda la API de WebSocket de Kalshi exigen autenticación incluso para datos públicos; por la sección 9.1 ("no uses endpoints privados"), KalshiGuard no los usa. Se documentó en `docs/FUENTES_DE_DATOS.md` y `docs/DECISIONES_ARQUITECTONICAS.md` (D7), y se agregó una prueba automática que falla si alguien agrega un método de libro de órdenes a `KalshiClient` sin revisar esa decisión.
- `kalshi_mapper.py`: mapea la forma real de un mercado de Kalshi (capturada en `tests/fixtures/kalshi_markets_open.json`) a `RawMarketInput`; prioriza `strike_type`/`floor_strike`/`cap_strike` estructurados sobre el texto, tal como `MarketDirectionInterpreter` ya esperaba desde la fase 2.
- `BinanceClient`: `bookTicker`, `depth`, `klines` — verificado contra `developers.binance.com` y contra producción real.
- `LocalOrderBook` / `subscribe_diff_depth` (`binance_orderbook.py`): reconstrucción del libro de órdenes de Binance con el procedimiento oficial de sincronización (instantánea + diferencias, validación `U`/`u`, detección de huecos, resincronización), probado exhaustivamente con casos sintéticos (flujo normal, buffering previo a la instantánea, descarte de eventos viejos, huecos en vivo y al cargar instantánea, resync completo).
- `ReadOnlyWebSocketClient` (`app/security/`): capa WebSocket de solo recepción, análoga a `ReadOnlyHttpClient` (sección 4.1).
- **Verificación manual contra producción** (no solo mocks): se ejecutó `KalshiClient` real contra `external-api.kalshi.com`, descargando mercados reales de la serie `KXBTC` e interpretándolos de punta a punta con `MarketDirectionInterpreter`; se ejecutó `BinanceClient` real contra `api.binance.com`, obteniendo el bid/ask real y una instantánea real del libro de BTCUSDT. Ambos confirmados funcionando con datos de producción, no simulados.
- 34 pruebas nuevas (69 en total de backend); las pruebas automatizadas usan `httpx.MockTransport` con la captura real de Kalshi (no llamadas de red en CI, para no depender de la disponibilidad de terceros).
- Nuevos documentos: `docs/FUENTES_DE_DATOS.md`, `docs/LIMITACIONES.md`; `docs/DECISIONES_ARQUITECTONICAS.md` y `docs/ARQUITECTURA.md` ampliados; `READ_ONLY_AUDIT.md`/`docs/AUDITORIA_SOLO_LECTURA.md` regenerados.
- ruff, mypy y pytest en verde.

No construido todavía: la orquestación en vivo de la ingesta (cuándo pedir instantáneas, reconectar, persistir observaciones) — eso es la fase 4. Los clientes y el sincronizador del libro existen y están probados de forma aislada, pero nada los ejecuta todavía de forma continua ni los persiste.

### Fase 4 (nota agregada durante la fase 5)

Durante la verificación en vivo de la fase 5 se encontraron y corrigieron dos problemas reales de la infraestructura de tareas periódicas construida en la fase 4:

1. **`market_discovery`/`kalshi_snapshots` nunca se ejecutaban**: el valor por defecto de `misfire_grace_time` de APScheduler (1 segundo) era demasiado estricto — con varias tareas de 5-10s compitiendo por el mismo bucle de eventos, estas dos tareas de 60s se declaraban "perdidas" (misfire) en *todos* los ciclos observados y, con `coalesce=True`, se descartaban sin ejecutarse nunca. Corregido en `app/workers/scheduler.py`: `misfire_grace_time` ahora es explícito y generoso (la mitad del intervalo de cada tarea, mínimo 10s).
2. **`kalshi_snapshots` bloqueaba a otras tareas de escritura**: al recorrer secuencialmente ~200 mercados reales dentro de una única transacción, mantenía el bloqueo de escritura de SQLite abierto durante toda la secuencia de llamadas de red, y `binance_tick` empezaba a saltarse ejecuciones ("maximum number of running instances reached"). Corregido en `app/workers/ingestion_jobs.py`: `_kalshi_snapshots_body` ahora confirma (`commit`) después de cada mercado, no una sola vez al final — lo que además mejora la resiliencia ante fallos parciales (sección 43).

Ambos se encontraron ejecutando el backend real contra producción durante varios minutos, no en la suite de pruebas unitarias (que usan mocks y no habrían revelado un problema de concurrencia real). Pruebas de regresión agregadas en `test_scheduler.py` y `test_ingestion_jobs.py`.

### Fase 4 — completada

Construido y verificado, incluyendo con el proceso real corriendo en vivo contra producción:

- Modelos SQLAlchemy 2 (sección 14): `Market`, `MarketSnapshot`, `BinanceTick`, `BinanceOrderbookSnapshot`/`BinanceOrderbookLevel`, `Candle`, `DataQualityEvent`, `AuditEvent`. Migración generada por autogenerate y aplicada (`fb42d6a69e47`).
- Repositorios idempotentes: `MarketRepository.upsert` (por `external_ticker`), `MarketSnapshotRepository.record` (deduplicación por hash de contenido — una prueba encontró y corrigió un desempate faltante en `latest_for_market` cuando dos observaciones comparten `provider_timestamp`), `BinanceRepository`, `DataQualityRepository`, `AuditRepository`.
- `DataQualityService` (sección 15): antigüedad, libros cruzados, profundidad insuficiente, diferencial amplio, hueco de secuencia, desalineación temporal — con una corrección de diseño real durante las pruebas (el umbral de desalineación no puede ser el *mayor* de los dos umbrales de antigüedad, porque entonces nunca podría dispararse sin que ya hubiera disparado antes la antigüedad individual; se corrigió a usar el *menor*).
- Servicios de ingesta: `MarketDiscoveryService`, `KalshiSnapshotService`, `BinanceIngestionService` (incluye el ciclo completo de resincronización del libro de Binance).
- `IngestionJobs` + `build_scheduler` (APScheduler, sección 43): cuatro tareas periódicas idempotentes, cada una con su propia sesión de base de datos, `max_instances=1`, registro de éxito/fallo en `AuditEvent`, y capacidad de desactivarse con `ENABLE_BACKGROUND_JOBS=false`. Integrado en el ciclo de vida de FastAPI (`lifespan`).
- **Verificación en vivo contra producción real** (no solo pruebas unitarias): se arrancó el backend completo con el planificador activo durante varios minutos. Se confirmó en la base de datos: **200 mercados reales** de la serie `KXBTC` descubiertos e interpretados (incluyendo tipos `PRICE_ABOVE_THRESHOLD_AT_CLOSE`, `PRICE_BELOW_THRESHOLD_AT_CLOSE` y `PRICE_WITHIN_RANGE`, todos `COMPATIBLE`), ticks reales de BTCUSDT, instantáneas reales del libro de órdenes de Binance en estado `SYNCHRONIZED`, y eventos de auditoría reales para cada ejecución exitosa. En el primer ciclo, `kalshi_snapshots` corrió antes de que `market_discovery` hubiera insertado mercados (ambas tareas se dispararon en el mismo instante inicial), por lo que no se guardó ninguna cotización todavía — comportamiento esperado que se autocorrige en el siguiente ciclo de 60 segundos, ya verificado también.
- 34 pruebas nuevas (103 en total) — dos bugs reales encontrados y corregidos por las propias pruebas (ver arriba). ruff, mypy y pytest en verde.
- Nuevo documento: `docs/RECUPERACION.md`.

No construido todavía: variables, modelos, calibración, motor de decisión (fases 5-9). El stream de WebSocket de Binance (`subscribe_diff_depth`, fase 3) está probado pero no conectado de forma continua dentro del proceso — el ciclo actual resincroniza por REST cada `BINANCE_ORDERBOOK_REFRESH_SECONDS`, una simplificación deliberada documentada en `docs/ARQUITECTURA.md`.

### Fase 5 — completada

Construido y verificado, incluyendo contra datos reales ingeridos en vivo:

- Siete módulos de variables (`app/features/`): `bitcoin_price_features.py` (retornos, volatilidad realizada, medias móviles, posición en rango, pendiente, rango verdadero, régimen de volatilidad — secciones 16.1-16.2), `orderbook_features.py` (diferencial, profundidad, desequilibrio, microprecio, concentración, liquidez cercana/lejana — sección 16.3), `wall_pressure_baseline.py` (baseline conceptual de paredes basado en z-score y persistencia — sección 17), `kalshi_features.py` (punto medio, diferencial, profundidad de un nivel, brecha de consistencia SÍ/NO, distancia a extremos, tiempo restante — sección 18, reutilizando las funciones genéricas de retorno/volatilidad de Bitcoin), `cross_features.py` (distancia al umbral normalizada, probabilidad estadística base de superar el umbral vía CDF normal sin deriva, desacuerdo modelo-mercado, velocidad de convergencia, liquidez relativa, cercanía al cierre — sección 19).
- `feature_vector_builder.py`: orquesta los siete módulos en un único `FeatureVector` versionado (`FEATURE_VECTOR_VERSION = "v1"`), serializado a JSON con hash de contenido; nunca deben llamarse los módulos por separado desde fuera de esta fase.
- Tabla `feature_vectors` (sección 14.8) y `FeatureVectorRepository`, con migración `8a64c0be0556`.
- Cierre de un vacío real detectado de la fase 4: las velas de Binance nunca se ingerían (existía el modelo y el cliente, pero ningún trabajo programado las pedía). Se agregó `BinanceIngestionService.refresh_candles`, la tarea `binance_candles`, y se hizo idempotente `BinanceRepository.record_candle` (antes creaba una fila nueva en cada sondeo en vez de actualizar la vela todavía abierta).
- **Dos bugs reales de concurrencia encontrados y corregidos ejecutando el proceso completo en vivo contra producción** (no en la suite de pruebas): el `misfire_grace_time` por defecto de APScheduler hacía que `market_discovery`/`kalshi_snapshots` nunca llegaran a ejecutarse, y `kalshi_snapshots` mantenía una única transacción de escritura abierta durante ~200 llamadas de red secuenciales, bloqueando a `binance_tick`. Ver la nota agregada arriba en el registro de la fase 4. Verificado tras la corrección: ambas tareas se ejecutan en cada ciclo sin bloquear a las demás, y `market_snapshots` se pobló para los 200 mercados reales en el ciclo siguiente al descubrimiento, como se esperaba.
- **Tercer bug real encontrado por la misma verificación en vivo**: al construir un `FeatureVector` con datos reales leídos de la base de datos (no sintéticos), Python lanzó `TypeError: can't compare offset-naive and offset-aware datetimes`. Causa raíz: SQLite no conserva el desplazamiento de zona horaria de un `datetime` al leerlo de vuelta (lo devuelve "naive"), a diferencia de PostgreSQL; `ensure_no_future_data` comparaba esos datetimes naive contra un `as_of` "aware" (`datetime.now(UTC)`). Esto habría afectado a **toda** fase futura que leyera un timestamp persistido (motor de decisión, resolución, evaluación). Corregido de raíz, no con un parche puntual: se creó `app/models/types.py::UTCDateTime`, un `TypeDecorator` que normaliza a UTC tanto al escribir como al leer, y se reemplazó `DateTime(timezone=True)` por `UTCDateTime()` en los ocho modelos existentes. No requirió una migración (el tipo físico de columna no cambia). Verificado: no hay diferencia de esquema (`alembic check`), la suite completa sigue en verde, y el mismo script de verificación con datos reales que antes fallaba ahora produce un `FeatureVector` completo y coherente (probabilidad base ≈1.7%, cotización real de Kalshi ≈0.5%, desacuerdo ≈1.2%, todos los valores dentro de rangos sensatos).
- Se ejecutó `build_feature_vector` con datos reales (no solo sintéticos) leídos de la base de datos poblada por la ingesta en vivo: mercado real de `KXBTC`, ticks y libro de órdenes reales de BTCUSDT.
- 93 pruebas nuevas (196 en total) — matemática de cada función verificada con valores calculados a mano, no solo "no lanza excepción". ruff, mypy y pytest en verde.
- Nuevo documento: `docs/VARIABLES.md`.

### Fase 6 — completada

Construido y verificado, incluyendo con el proceso real corriendo en vivo contra producción:

- `ProbabilityService` + `NoChampionModel` (sección 29): hasta la fase 8 no existe ningún modelo entrenado; `NoChampionModel.predict` siempre devuelve `None`, y `ProbabilityService.assess` traduce eso honestamente en `available=False` con el motivo `NO_CHAMPION_MODEL` — nunca en una probabilidad inventada.
- `MarketProbabilityService` (sección 27): `compute_edge(probabilidad_modelo, coste_efectivo, margen_incertidumbre)` implementa la fórmula exacta de la ventaja; usa el punto medio de Kalshi como probabilidad de mercado y `yes_ask`/`no_ask` como coste conservador (no el punto medio), marcando `LOW_DEPTH`/`WIDE_SPREAD` como no confiable en vez de operar sobre un precio no fiable.
- `RiskAssessmentService` (sección 24): combina compatibilidad, calidad de datos, cercanía al cierre, régimen de volatilidad, incertidumbre del modelo y desacuerdo modelo-mercado en `ALTO`/`MEDIO`/`BAJO`.
- `DecisionEngine` (sección 29): el orden pseudológico completo — compatibilidad → mercado abierto → calidad de datos → disponibilidad de modelo → riesgo → incertidumbre → fiabilidad del precio de mercado → ventaja suficiente → traducción dirección/lado — implementado como una cadena de retornos tempranos explícita, con 13 pruebas cubriendo cada rama.
- `DecisionOrchestrator`: une variables (fase 5), calidad (fase 4), probabilidad, probabilidad de mercado, riesgo y el motor de decisión en un único `run_for_market`, reconstruyendo `NormalizedMarket` desde la fila persistida de `Market` (recalculando `favorable_direction_yes/no` en vez de guardarlos, para que no puedan desincronizarse) y persistiendo un `DecisionRecord` inmutable en cada ejecución.
- Tabla `decision_records` (sección 14.9, migración `0c50983d4cb8`) y su repositorio: solo inserción, salvo `attach_resolution` (reservado para la fase 7), que únicamente toca los campos de resolución y nunca la predicción original.
- `DecisionPresentationService`: la única pieza que produce el contrato JSON exacto de la sección 32 — todo en español, redondeado según la sección 55, máximo 3 razones, sin fugar ningún detalle interno (nombres de features, campeón/retador, etc.). `presentation/reason_texts.py` traduce los motivos internos a frases en español.
- Endpoints nuevos: `GET /markets`, `GET /markets/{id}`, `GET /markets/{id}/presentation`, `GET /decisions/latest`, `GET /decisions/history` — con selección automática del primer mercado abierto y compatible cuando no se especifica `market_id` (una simplificación deliberada frente al scoring de prioridad completo de la sección 53).
- Frontend: `PaginaPrincipal.tsx` reescrita para mostrar la decisión completa (resultado, probabilidad, ventaja, riesgo, calidad de datos) con divulgación progresiva de las razones ("Ver por qué", sección 37), consumida vía TanStack Query con refresco cada 15s.
- **Bug real encontrado y corregido por inspección de código, no por pruebas**: `GET /decisions/history` resolvía el mercado automáticamente (`_resolve_market`, que ya selecciona el primero abierto y compatible si no se pasa `market_id`) y acto seguido lanzaba una excepción contradictoria `if market_id is None: raise HTTPException(...)`, dejando la auto-selección inalcanzable. Corregido eliminando el bloque de excepción sobrante.
- **Bug real de severidad alta encontrado por verificación en vivo contra producción** (ninguna prueba unitaria lo habría detectado, porque los datos sintéticos de las pruebas usan el mismo timestamp para "proveedor" y "recibido"): `DecisionOrchestrator` alimentaba a `DataQualityService` con `kalshi_snapshot.provider_timestamp` (el campo `updated_time` de Kalshi — cuándo el **precio** del mercado cambió por última vez) como si fuera la frescura de nuestra propia ingesta, contra un umbral (`STALE_KALSHI_SECONDS=30`) pensado para medir si *nuestro sondeo* sigue funcionando. Como la mayoría de los mercados de rango de BTC de una hora no reprecian cada 30 segundos, esto marcaba `STALE_DATA` de forma permanente en prácticamente **todos** los mercados sanos y recién sondeados, forzando el 100 % de los `decision_records` a `FALTAN DATOS` sin importar cuántos ciclos de ingesta pasaran (confirmado en vivo: 2200 registros, 100 % `MISSING_DATA`, con `market_snapshots` ya poblado y creciendo). Corregido en `app/services/decision_orchestrator.py` usando `kalshi_snapshot.received_timestamp` (cuándo *nosotros* lo obtuvimos) en su lugar. Verificado tras la corrección: en el ciclo siguiente aparecieron registros `VALIDACIÓN EN CURSO` con calidad `ACEPTABLE`/`BUENA` y motivo `NO_CHAMPION_MODEL` — el resultado honesto esperado, alcanzado ahora por el camino completo y no bloqueado artificialmente.
- **Segundo bug real encontrado durante la misma verificación en vivo**: `GET /system/status` seguía siendo el stub codificado a mano de la fase 1 (`kalshi_conectado`/`binance_conectado`/`datos_actualizados` siempre `False`, con una nota literal "Fase 1: ingesta real todavía no implementada"), a pesar de que la ingesta real lleva funcionando desde la fase 4. El frontend mostraba "No/No/No" de forma engañosa mientras 200 mercados se ingerían activamente. Corregido conectándolo a datos reales: se agregaron `MarketSnapshotRepository.latest_received_timestamp()` y `BinanceRepository.latest_tick()`, y el endpoint ahora calcula "conectado" comparando la antigüedad de la observación más reciente de cada proveedor contra un margen generoso sobre su intervalo de sondeo configurado. Verificado en el navegador contra el backend en vivo: pasó de "No/No/No" a "Sí/Sí/Sí" tras reiniciar con la corrección.
- **Verificación en vivo contra producción real**: backend completo arrancado con el planificador activo, 200 mercados reales descubiertos, `market_snapshots` poblado para los 200, y `decision_records` acumulando resultados honestos tanto `FALTAN DATOS` (mercados con calidad insuficiente) como `VALIDACIÓN EN CURSO` (calidad aceptable/buena, sin campeón todavía) — nunca un `SUBE`/`BAJA` inventado, como exige la sección 4.4. Frontend verificado en el navegador contra ese backend real: renderiza la tarjeta de decisión completa en español, sin fugas de inglés, con la divulgación progresiva de razones funcionando ("Los datos disponibles están atrasados o son inconsistentes.").
- 66 pruebas nuevas de backend (262 en total, incluidas 3 nuevas de `/system/status` agregadas junto con su corrección) — ruff, mypy y pytest en verde; frontend: `tsc -b --noEmit`, `vitest run` (6 pruebas) y `vite build` en verde.

No construido todavía: resolución de mercados cerrados y evaluación de calibración (fase 7), cualquier modelo entrenado real (fase 8 — `NoChampionModel` sigue siendo la única implementación de `ChampionModelPort`), deriva y reentrenamiento (fase 9).

No construido todavía: modelos entrenados, calibración, motor de decisión, presentación (fases 6-9). Las variables de flujo (sección 16.4, requieren el stream de operaciones agregadas de Binance) y la profundidad multinivel de Kalshi siguen sin implementarse por las limitaciones ya documentadas (`docs/LIMITACIONES.md`); tampoco se implementó el retraso aparente entre proveedores ni la sensibilidad de Kalshi al subyacente (sección 19), que requerirían una regresión de correlación cruzada no trivial.
