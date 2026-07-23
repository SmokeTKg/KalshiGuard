# Flujo de datos

Recorrido completo desde la ingesta pública hasta la decisión mostrada al
usuario y su evaluación posterior. Cada paso enlaza al documento que lo
detalla en profundidad.

## 1. Ingesta periódica (`app/workers/scheduler.py`, sección 43)

Con `ENABLE_BACKGROUND_JOBS=true`, siete tareas de intervalo fijo corren en
segundo plano (`app/workers/ingestion_jobs.py::IngestionJobs`), cada una con
`max_instances=1` (nunca se solapa consigo misma) y su propia captura de
errores (un fallo en una tarea no bloquea a las demás ni a la API):

| Tarea | Intervalo por defecto | Qué hace |
| --- | --- | --- |
| `market_discovery` | 60s | Descubre y normaliza mercados KXBTC nuevos/actualizados (`MarketDirectionInterpreter`, fase 2). |
| `kalshi_snapshots` | 60s | Persiste el mejor bid/ask público de cada mercado abierto (`app/repositories/market_snapshot_repository.py`). |
| `binance_tick` | 5s | Persiste el último precio de BTCUSDT. |
| `binance_orderbook_refresh` | 10s | Resincroniza el libro de órdenes de Binance por REST (fase 3: no hay conexión WebSocket continua dentro del proceso). |
| `binance_candles` | 30s | Persiste velas recientes de BTCUSDT. |
| `decision_cycle` | 15s | Ver paso 2. |
| `outcome_resolution` | 120s | Ver paso 4. |

Fuentes de datos exactas (endpoints, verificación contra producción real):
[`docs/FUENTES_DE_DATOS.md`](FUENTES_DE_DATOS.md).

## 2. Ciclo de decisión (`DecisionOrchestrator`, fase 6)

Por cada mercado abierto y compatible, `decision_cycle` construye
`FeatureVectorInputs` a partir de la última instantánea persistida de Kalshi y
Binance (`build_feature_vector`, fase 5 — ver
[`docs/VARIABLES.md`](VARIABLES.md)) y encadena:

1. **Calidad de datos** (`DataQualityService`) — antigüedad, consistencia
   entre libros, secuencias — usando siempre `received_timestamp` (cuándo
   KalshiGuard obtuvo el dato), no `provider_timestamp` (que en Kalshi solo
   cambia cuando el precio se mueve, no en cada sondeo).
2. **Probabilidad del modelo** (`ProbabilityService` + el campeón vigente,
   fase 8 — ver [`docs/ENTRENAMIENTO.md`](ENTRENAMIENTO.md) y
   [`docs/CALIBRACION.md`](CALIBRACION.md)).
3. **Probabilidad de mercado** (`MarketProbabilityService`, del propio precio
   de Kalshi).
4. **Riesgo** (`RiskAssessmentService`) — combina calidad, ventaja,
   incertidumbre y deriva (fase 9, ver [`docs/DERIVA.md`](DERIVA.md)).
5. **Motor de decisión** (`DecisionEngine`) — produce uno de los seis estados
   cerrados (ver [`docs/MODELO_DE_DECISION.md`](MODELO_DE_DECISION.md)).
6. **Persistencia inmutable** del resultado en `decision_records`
   (`DecisionRecordRepository`).

## 3. Presentación (frontend)

El frontend (React + TanStack Query) consulta `GET /decisions/latest` y
`GET /system/status` y renderiza el estado, la explicación y el panel de
estado del sistema — todo en español (ver
[`docs/INTERFAZ_EN_ESPAÑOL.md`](INTERFAZ_EN_ESPAÑOL.md)). Nunca calcula nada
por su cuenta: solo muestra lo que el backend ya decidió y persistió.

## 4. Resolución de resultados (`OutcomeResolver`, fase 7)

Cuando un mercado ya cerrado tiene decisiones sin resolver,
`outcome_resolution` consulta únicamente `GET /markets/{ticker}` (nunca
Binance, sección 31) y, si Kalshi ya declaró un resultado oficial
(`status="finalized"`, `result` en `"yes"`/`"no"`), clasifica cada decisión
pendiente como acierto, error o abstención
(`app/domain/outcome_classification.py`) y la persiste. Ver
[`docs/RESOLUCION_Y_EVALUACION.md`](RESOLUCION_Y_EVALUACION.md).

## 5. Métricas y deriva (fases 7 y 9)

`EvaluationMetricsService` calcula Brier score, pérdida logarítmica, error de
calibración, tasa de acierto y de abstención sobre las decisiones ya
resueltas (`GET /decisions/metrics`). `DriftDetectionService` compara una
ventana reciente contra una ventana base para detectar cambios de
comportamiento (ver `docs/DERIVA.md`).

## 6. Entrenamiento y promoción de modelos (manual, fase 8)

Fuera del ciclo en línea: `scripts/train_model.py` reconstruye ejemplos
históricos directamente desde las APIs públicas (nunca desde la base de datos
operativa), entrena, valida con walk-forward y, si un candidato supera los
criterios de la sección 24 y no hay deriva severa, lo promueve a campeón. El
siguiente `decision_cycle` lo carga automáticamente
(`load_champion_model`, con verificación de hash — ver
[`docs/SEGURIDAD.md`](SEGURIDAD.md)). Nunca se ejecuta automáticamente. Ver
`docs/ENTRENAMIENTO.md`.

## Diagrama resumido

```text
Kalshi/Binance (públicos)
        │  (ReadOnlyHttpClient, solo GET)
        ▼
Ingesta periódica ── persiste ──▶ market_snapshots / binance_ticks / candles
        │
        ▼
decision_cycle (cada 15s)
  FeatureVector ─▶ DataQuality ─▶ Probabilidad(modelo) ─▶ Probabilidad(mercado)
                                                │
                                                ▼
                                        RiskAssessment ─▶ DecisionEngine
                                                │
                                                ▼
                                    decision_records (inmutable)
                                                │
                        ┌───────────────────────┼───────────────────────┐
                        ▼                       ▼                       ▼
                  Frontend (ES)        outcome_resolution        EvaluationMetrics /
                  GET /decisions/*     (mercados cerrados)       DriftDetection
                                                │
                                                ▼
                                   scripts/train_model.py (manual)
                                                │
                                                ▼
                                    trained_models (candidato → campeón)
```
