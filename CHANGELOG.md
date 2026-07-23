# Changelog

## Fase 10 — Auditoría final

- **Brecha de seguridad real encontrada y corregida**: `load_champion_model` (fase 8) nunca verificaba el hash SHA-256 del artefacto de modelo antes de deserializarlo con `joblib.load` (basado en `pickle`, capaz de ejecutar código arbitrario si el archivo fue modificado) — violación directa de la sección 41 ("Verificación de hash antes de cargar un modelo"). Corregido; nuevo `tests/test_champion_model.py` (7 pruebas) cubre carga sin campeón, artefacto ausente, hash no coincidente y manipulación posterior al registro.
- Nuevo middleware de seguridad (`app/security/http_middleware.py`): encabezados de seguridad (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy`) y límite de tamaño de solicitud (16 KiB) en toda respuesta de la API — sección 41.
- Dependencias fijadas: `backend/requirements-lock.txt` (nuevo) usado como restricción (`-c`) en CI y en `backend/Dockerfile`; frontend cambia `npm install` por `npm ci` en CI y en `frontend/Dockerfile`, que ahora sí copia `package-lock.json`. Escaneo de dependencias añadido a CI (`pip-audit`, `npm audit --omit=dev`) — sin vulnerabilidades en lo que se envía a producción; una cadena de advisories conocida en herramientas de compilación (`esbuild`/`vite`/`vitest`, nunca en el paquete servido) queda documentada como pendiente de mantenimiento futuro en `docs/SEGURIDAD.md`.
- `docker-compose.yml`: se quitó la exposición del puerto de PostgreSQL al host (solo necesario dentro de la red interna de Compose); nuevos `.dockerignore` en `backend/` y `frontend/`.
- Nuevo `scripts/verificar_interfaz_espanol.py` (sección 47): escanea literales de cadena y texto JSX (nunca identificadores de código) en busca de términos en inglés, con excepciones documentadas; incluido en CI.
- Auditoría de solo lectura (`READ_ONLY_AUDIT.md`/`docs/AUDITORIA_SOLO_LECTURA.md`) regenerada para cubrir las fases 5-10: se encontró y corrigió que el escaneo automático (`test_read_only_guard.py`) nunca cubrió `backend/scripts/`, que desde la fase 8 sí hace llamadas reales a Kalshi/Binance (`DatasetBuilder`).
- Ocho documentos requeridos por la sección 48 que faltaban: `FLUJO_DE_DATOS.md`, `ENTRENAMIENTO.md`, `CALIBRACION.md`, `DERIVA.md`, `SEGURIDAD.md`, `INTERFAZ_EN_ESPAÑOL.md`, `OPERACION.md`, `DESPLIEGUE.md`. `DERIVA_Y_OPERACION.md` (fase 9) se dividió en `DERIVA.md`/`OPERACION.md`, sus nombres canónicos.
- Gap documentado honestamente, no conectado de forma apresurada: `data_quality_events` (sección 14.14, tabla y repositorio desde la fase 4) sigue sin usarse — `DataQualityService.assess()` es deliberadamente sin estado y persiste su resultado como parte de cada `DecisionRecord`, no como incidentes abiertos/cerrados independientes; conectarlo exigiría un diseño (por mercado vs. global, costo en consultas por ciclo) que ninguna fase anterior especificó. Ver `docs/LIMITACIONES.md`.
- 10 pruebas nuevas de backend (355 en total: 7 de verificación de hash + 3 de middleware de seguridad), cobertura 93 % sobre `app/`. Sin cambios en frontend (12 pruebas siguen en verde). ruff, mypy, pytest, tsc, eslint, vitest y vite build en verde.

## Fase 9 — Deriva y operación

- `DriftDetectionService`: observa calibración reciente frente al Brier de entrenamiento del campeón, tasa de abstención reciente vs. base, calidad de datos insuficiente reciente vs. base, y frecuencia de mercados abiertos vs. un mínimo esperado — con muestra mínima exigida en cada comparación antes de arriesgar una severidad.
- Integrado en la cadena de decisión ya existente sin ramas nuevas: deriva `SEVERE` eleva el riesgo a `ALTO` (bloquea la señal, reutilizando la regla ya existente) y `MINOR` a `MEDIO`; `decide_promotion` rechaza cualquier candidato ante deriva severa.
- Nueva tabla `drift_events` (auditoría de cada señal detectada) y nuevo campo `deriva` en `GET /system/status`, mostrado en el frontend.
- Nuevo CLI `scripts/rollback_model.py`: expone la reversión inmediata ya existente (fase 8) como comando manual, deliberadamente no automático.
- Verificado en vivo contra producción: al arrancar con 0 mercados, la deriva marcó honestamente "cambio importante"; tras el primer ciclo de descubrimiento, volvió a "sin cambios relevantes" — sin ningún error en la cadena de decisión.
- 15 pruebas nuevas de backend (345 en total), 1 nueva de frontend (12 en total). Nuevo documento `docs/DERIVA_Y_OPERACION.md`.

## Fase 8 — Modelos (walk-forward, calibración, campeón/retador)

- `DatasetBuilder`: reconstruye ejemplos de entrenamiento reales a partir de mercados de KXBTC ya liquidados + velas históricas de Kalshi y Binance, sin tocar la base de datos operativa — reutiliza el mismo intérprete de mercados y el mismo `build_feature_vector` que el sistema en vivo.
- Hallazgo real: ~95 % de los mercados de rango de KXBTC ya son prácticamente obvios (probabilidad implícita fuera de `[0.02, 0.98]`) en el instante de la decisión; se filtra el conjunto de entrenamiento por banda de probabilidad para entrenar sobre la misma población que el sistema en vivo consideraría.
- Validación temporal walk-forward, regresión logística calibrada (`class_weight="balanced"`) y `HistGradientBoostingClassifier` retador, con Brier score/pérdida logarítmica/error de calibración compartidos con la fase 7 (`app/domain/probability_metrics.py`), comparación contra la probabilidad de mercado y una frecuencia histórica por segmento, y criterios de promoción campeón/retador (sección 24).
- Bug real de compatibilidad con scikit-learn ≥ 1.6 encontrado y corregido: `cv="prefit"` fue reemplazado por `FrozenEstimator`, que además sigue exigiendo validación cruzada interna para calibrar — ajustado a 2 pliegues dado el desequilibrio real de clases de KXBTC.
- Nuevas tablas `training_runs` y `trained_models` (registro campeón/retador, nunca borra una fila); `ChampionRegistryModel` — la implementación real de `ChampionModelPort` — ya está conectada a `DecisionOrchestrator` y a `GET /system/status`.
- Nuevo CLI `scripts/train_model.py` (deliberadamente fuera del planificador automático) y nuevo documento `docs/VALIDACION_MODELOS.md`.
- Ejecutado en vivo contra producción real: de 1500 mercados liquidados, 90 ejemplos retenidos (8 SÍ / 82 NO) — muy pocos para que ningún pliegue walk-forward tuviera diversidad de clase suficiente, así que ambos algoritmos devolvieron honestamente "sin datos suficientes" y no se promovió ningún modelo. Comportamiento correcto esperado, no una falla.

## Fase 7 — Resolución y evaluación

- `OutcomeResolver` (sección 31): busca mercados cerrados con decisiones sin resolver, consulta el resultado oficial real de Kalshi (`GetMarket`, nunca Binance), y adjunta la resolución sin tocar la predicción original.
- `ResolutionStatus` (`PENDING`/`HIT`/`MISS`/`ABSTENTION`) derivado por `classify_resolution`, una función pura que compara el lado favorecido contra el resultado oficial — persistido para permitir filtrado indexado en el historial.
- `EvaluationMetricsService` (sección 14.13): precisión de señales, tasa de abstención, cobertura (calculables hoy); Brier score, pérdida logarítmica y error de calibración implementados y probados, pero honestamente `None` sobre datos reales hasta que exista un modelo (fase 8).
- `GET /decisions/history` ampliado (todos los mercados, filtros por estado/mercado/fecha, paginación) y nuevo `GET /decisions/metrics`; nueva tarea periódica `outcome_resolution`.
- Frontend: página de "Historial" con tabla filtrable y métricas siempre junto a su tamaño de muestra, sin celebrar aciertos ni esconder errores.
- Verificado en vivo contra producción: valores reales de Kalshi para mercados liquidados confirmados (`status="finalized"`, `result="yes"|"no"`) antes de implementar el resolver contra esos valores exactos; la tarea `outcome_resolution` corrió sin errores contra producción real en cada ciclo.
- 26 pruebas nuevas de backend (288 en total), 5 nuevas de frontend (11 en total). Nuevo documento `docs/RESOLUCION_Y_EVALUACION.md`.

## Fase 6 — Decisión inicial segura y presentación

- `ProbabilityService`/`NoChampionModel`, `MarketProbabilityService`/`compute_edge`, `RiskAssessmentService` y `DecisionEngine` (secciones 24, 27, 29): la cadena pseudológica completa de decisión, honesta por diseño — sin modelo entrenado todavía, el resultado es `VALIDACIÓN EN CURSO`, nunca un `SUBE`/`BAJA` simulado.
- `DecisionOrchestrator`: une variables, calidad de datos, probabilidad, ventaja de mercado y riesgo en un ciclo por mercado, persistiendo un `DecisionRecord` inmutable (tabla `decision_records`, migración `0c50983d4cb8`).
- `DecisionPresentationService`: contrato JSON exacto de la sección 32, español, redondeado, máximo 3 razones, sin fugar detalles internos.
- Endpoints `GET /markets`, `/markets/{id}`, `/markets/{id}/presentation`, `/decisions/latest`, `/decisions/history`; frontend con tarjeta de decisión completa y divulgación progresiva de razones ("Ver por qué").
- Dos bugs reales encontrados por verificación en vivo contra producción (ninguno detectable con los datos sintéticos de las pruebas unitarias): `DecisionOrchestrator` usaba el `updated_time` de Kalshi (cuándo cambió el precio del mercado) en vez de cuándo lo recibimos nosotros para medir frescura, forzando el 100 % de las decisiones a `FALTAN DATOS` de forma permanente en mercados sanos y recién sondeados; y `/system/status` seguía siendo el stub codificado de la fase 1 (`False`/`False`/`False`), ahora conectado a datos reales de ingesta.
- 66 pruebas nuevas de backend (262 en total); frontend: `tsc`, `vitest` (6 pruebas) y `vite build` en verde.

## Fase 5 — Variables

- Siete módulos de variables (Bitcoin: precio/retorno/volatilidad; libro de órdenes de Binance; baseline conceptual de paredes; Kalshi; cruzadas), orquestados en `feature_vector_builder.build_feature_vector` con versionado y hash de contenido.
- Probabilidad estadística base de superar el umbral vía distribución normal estándar sin deriva (`statistics.NormalDist`, librería estándar — sin dependencias nuevas).
- Tabla `feature_vectors` y su repositorio.
- Cerrado un vacío de la fase 4: las velas de Binance nunca se ingerían; se agregó la tarea periódica correspondiente y se hizo idempotente `record_candle`.
- Tres bugs reales encontrados y corregidos ejecutando el backend completo en vivo contra producción (ninguno lo habría detectado la suite de pruebas con mocks): `misfire_grace_time` de APScheduler demasiado estricto (las tareas de 60s nunca se ejecutaban); una transacción SQLite de larga duración en `kalshi_snapshots` que bloqueaba a otras tareas de escritura; y SQLite no conservando `tzinfo` en columnas de fecha/hora, que rompía la comparación de timestamps (corregido de raíz con `app/models/types.py::UTCDateTime`).
- 93 pruebas nuevas; nuevo documento `docs/VARIABLES.md`.

## Fase 4 — Persistencia e ingesta

- Modelos SQLAlchemy 2 para `markets`, `market_snapshots`, `binance_ticks`, `binance_orderbook_snapshots`/`levels`, `candles`, `data_quality_events`, `audit_events`; migración generada y aplicada.
- Repositorios idempotentes (upsert por ticker, deduplicación por hash de contenido).
- `DataQualityService`: antigüedad, libros cruzados, profundidad insuficiente, diferencial amplio, huecos de secuencia, desalineación temporal entre proveedores.
- Servicios de ingesta que unen clientes (fase 3) + dominio (fase 2) + repositorios: descubrimiento de mercados, cotizaciones de Kalshi, ticks y libro de Binance con resincronización.
- Cuatro tareas periódicas (APScheduler) con bloqueo, sesiones propias, auditoría de cada ejecución, y capacidad de desactivarse por configuración.
- Verificado en vivo contra producción real: 200 mercados reales de Kalshi descubiertos e interpretados, ticks y libro de órdenes reales de Binance persistidos.
- 34 pruebas nuevas (103 en total); dos bugs reales corregidos (desempate de `latest_for_market`, umbral de desalineación temporal). Nuevo documento `docs/RECUPERACION.md`.

## Fase 3 — Clientes de datos (Kalshi, Binance)

- `KalshiClient`: cliente de solo lectura sobre los cuatro endpoints públicos de Kalshi (mercados, mercado individual, eventos, velas). Sin método de libro de órdenes: ese endpoint y toda la API de WebSocket de Kalshi exigen autenticación, y la sección 9.1 prohíbe usar endpoints privados (decisión documentada en `docs/DECISIONES_ARQUITECTONICAS.md`, D7).
- `kalshi_mapper.py`: traduce mercados reales de Kalshi a `RawMarketInput`, priorizando umbrales estructurados (`strike_type`/`floor_strike`/`cap_strike`) sobre texto.
- `BinanceClient`: bookTicker, depth snapshot, klines.
- `LocalOrderBook` / `subscribe_diff_depth`: reconstrucción del libro de órdenes de Binance con validación de continuidad de secuencia, detección de huecos y resincronización, siguiendo el procedimiento oficial de Binance.
- `ReadOnlyWebSocketClient`: capa WebSocket de solo recepción.
- Verificado contra producción real (no solo mocks): descarga real de mercados `KXBTC` de Kalshi interpretados de punta a punta, y bid/ask + instantánea real de BTCUSDT en Binance.
- 34 pruebas nuevas (69 en total); nuevos documentos `docs/FUENTES_DE_DATOS.md`, `docs/LIMITACIONES.md`.

## Fase 2 — Dominio y MarketDirectionInterpreter

- `RawMarketInput` / `NormalizedMarket`: entidades de dominio independientes de proveedor (sección 7).
- `MarketDirectionInterpreter`: interpreta título/subtítulo/reglas (o umbrales estructurados, con prioridad) en ocho tipos de evento reconocidos; nunca infiere dirección de palabras sueltas; declara `MERCADO NO COMPATIBLE` con motivo explícito ante activo no-Bitcoin, métrica no direccional, contradicción o formato desconocido.
- `translate_direction_to_side`: traducción pura dirección→lado (sección 8); `None` explícito para mercados de rango/trayectoria en vez de adivinar.
- 24 pruebas nuevas (35 en total) cubriendo formulaciones múltiples; dos bugs de regex reales encontrados y corregidos por las propias pruebas.
- Nuevos documentos: `docs/INTERPRETACION_DE_MERCADOS.md`, `docs/GLOSARIO.md`.

## Fase 1 — Base del monorepositorio

- Estructura de monorepositorio (`backend/`, `frontend/`, `docs/`, `data/`, `scripts/`, `.github/workflows/`).
- Backend FastAPI con `/api/v1/health`, `/api/v1/readiness`, `/api/v1/system/status`; configuración tipada validada al inicio; registro estructurado en JSON; SQLAlchemy 2 async + Alembic (sin tablas de dominio todavía).
- `ReadOnlyHttpClient`: cliente HTTP restringido a `GET` para proveedores externos, más pruebas automáticas de solo-lectura.
- Diccionario central de textos en español (`app/presentation/spanish_dictionary.py`) y enums internos en inglés (`app/domain/enums.py`) para los seis estados operativos.
- Frontend React + TypeScript + Vite + TanStack Query, con una página principal en español que consume `/system/status` y muestra el aviso de riesgo.
- Docker Compose (backend + frontend + PostgreSQL) y Dockerfiles — escritos por inspección, no verificados en este entorno por falta de Docker.
- CI de GitHub Actions: lint, tipado, pruebas backend y frontend, auditoría de solo lectura, migración en base temporal, build de frontend.
- `docs/PLAN_DE_IMPLEMENTACION.md`, `docs/CONTEXTO_BOT_ANTERIOR.md`, `README.md`, `README_ES.md`, `READ_ONLY_AUDIT.md`, `docs/AUDITORIA_SOLO_LECTURA.md`.
- 11 pruebas de backend y 2 de frontend, todas en verde; ruff, mypy y tsc sin errores.
