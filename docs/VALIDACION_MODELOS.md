# Validación de modelos (fase 8)

Documenta `backend/app/ml/` (`dataset.py`, `feature_keys.py`, `walk_forward.py`,
`baselines.py`, `training_service.py`, `champion_model.py`) y
`backend/scripts/train_model.py`. Implementa las secciones 20-24 del
especificación.

## Objetivo predictivo (sección 20.1)

```text
y_evento = 1 si el resultado oficial de Kalshi es SÍ
y_evento = 0 si el resultado oficial de Kalshi es NO
```

Solo se etiqueta después de la resolución oficial — igual que `OutcomeResolver`
(fase 7), nunca antes. El objetivo direccional auxiliar (sección 20.2, SUBE/BAJA
de Bitcoin) no se modela por separado: para los tipos de mercado que
KalshiGuard interpreta (umbral y rango, sección 7), el resultado oficial de
Kalshi ya es la correspondencia exacta con el precio de Bitcoin, así que un
segundo objetivo auxiliar no aportaría nada que el principal no tuviera ya.

## Construcción del conjunto de datos (`DatasetBuilder`)

No usa la base de datos operativa de KalshiGuard: reconstruye ejemplos
históricos reales directamente desde las APIs públicas de Kalshi y Binance,
para cada mercado de la serie `KXBTC` ya liquidado (`GET /markets?status=settled`).
Reutiliza sin cambios el mismo `MarketDirectionInterpreter` (fase 2) y el mismo
`build_feature_vector` (fase 5) que usa el sistema en vivo, para que un
ejemplo de entrenamiento sea matemáticamente idéntico a como se habría visto
una decisión real en ese instante — nunca una aproximación separada de las
variables.

### Limitación real: qué no se puede reconstruir históricamente

Ni Kalshi ni Binance exponen el historial de su libro de órdenes por API
pública — ambos proveedores solo entregan el estado *actual*. Esto significa
que cualquier variable derivada de un libro de órdenes (`binance_spread_bps`,
`binance_imbalance`, profundidad de Binance, `wall_pressure_score`,
`kalshi_depth`, `relative_liquidity`) solo existe en una decisión en vivo, no
en un ejemplo reconstruido para entrenamiento. `app/ml/feature_keys.py`
(`TRAINABLE_FEATURE_KEYS`) documenta exactamente ese subconjunto — el modelo
entrenado nunca ve ni depende de las variables que no puede tener en el
momento de entrenar, y en producción (`ChampionRegistryModel.predict`) solo se
le entregan esas mismas variables, aunque el `FeatureVector` en vivo tenga
muchas más.

Para reconstruir las variables de precio de Kalshi (punto medio, diferencial,
brecha de consistencia) se usa el endpoint público de velas de un mercado
(`GET .../candlesticks`, período de 1 minuto), verificado contra producción
real el 2026-07-22: el precio SÍ/NO de cada minuto está disponible, pero no el
tamaño de la mejor oferta/demanda — por eso `kalshi_depth` queda fuera del
conjunto entrenable (sería siempre 0, sin ninguna señal real que aprender).

### Filtrado por banda de probabilidad: un hallazgo real, no un ajuste cosmético

Al construir el primer conjunto de datos de prueba se encontró que la gran
mayoría de los mercados de rango de KXBTC (aproximadamente el 95 %) tienen una
probabilidad implícita de mercado menor a 0.02 o mayor a 0.98 en el instante de
la decisión — es decir, el propio mercado ya los consideraba prácticamente
decididos. Esto es consistente con cómo Kalshi estructura estos mercados:
ofrece muchos umbrales/rangos por hora, y solo uno o pocos terminan siendo
relevantes cerca del precio real. Entrenar sobre esa población completa
significaría que el modelo aprendería sobre todo a predecir lo obvio, no a
discriminar en los casos donde realmente hay incertidumbre — exactamente los
únicos casos en los que `DecisionEngine` (fase 6) podría llegar a considerar
una señal, ya que el resto nunca pasaría el filtro de ventaja suficiente ni de
calidad de datos en producción.

Por eso `DatasetBuilder.build` acepta un `probability_band` opcional (por
defecto `(0.03, 0.97)` en `scripts/train_model.py`): filtra el conjunto de
entrenamiento a la misma población operativa que el sistema en vivo
consideraría, no a la población completa de mercados listados. Esto también
tiene una ventaja práctica real: comprobar la probabilidad de Kalshi (una sola
llamada) antes de pedir las velas de Binance (la llamada más cara) evita
aproximadamente la mitad de las solicitudes de red al construir un conjunto de
datos grande.

### Desequilibrio de clases

Incluso dentro de la banda filtrada, la proporción de SÍ es baja (varios
puntos porcentuales, no cercana a 50/50) — un reflejo real de cómo se
estructuran estos mercados, no un error de muestreo. `_build_estimator` usa
`class_weight="balanced"` en ambos algoritmos para evitar la solución
degenerada de "predecir siempre NO"; la calibración (ver abajo) se ajusta
después, sobre las etiquetas reales sin reponderar, para que la probabilidad
final calibrada siga siendo honesta frente a la tasa base real.

## Validación temporal walk-forward (sección 23, `app/ml/walk_forward.py`)

Divide el conjunto de datos (ya ordenado por `decision_time`) en pliegues
contiguos y no solapados: entrenar con una ventana, calibrar con la que le
sigue, evaluar con la posterior a esa, avanzar y repetir. Ningún pliegue
evalúa jamás sobre datos anteriores o iguales a los usados para entrenar o
calibrar ese mismo pliegue.

Métricas calculadas por pliegue y agregadas (media y desviación estándar entre
pliegues, como medida de estabilidad):

- Brier score, pérdida logarítmica, error de calibración (`app/domain/probability_metrics.py`,
  compartido con `EvaluationMetricsService` de la fase 7).
- Cobertura, tasa de abstención (triviales aquí: 1.0 y 0.0, porque cada
  ejemplo del conjunto de entrenamiento ya tiene una probabilidad — la
  abstención real ocurre en producción, no en el conjunto de validación).
- Precisión de SUBE/BAJA (umbral 0.5 sobre la probabilidad calibrada) y
  precisión combinada de señales.
- Comparación contra la probabilidad implícita del mercado (`kalshi_yes_mid`
  en el instante de la decisión) y contra una frecuencia histórica por
  segmento (`HistoricalFrequencyBaseline`, ajustada solo con la ventana de
  entrenamiento de cada pliegue).
- Desglose por tipo de evento (umbral vs. rango) y por contenedor de
  horizonte (`app/ml/baselines.py::segment_by_horizon_bucket`).

**Simplificación documentada**: el desglose por régimen de volatilidad y por
liquidez (también mencionados en la sección 23) no se implementó todavía como
segmentos separados — el volumen de datos disponible en esta fase (limitado
por la ventana histórica práctica de esta verificación) no lo justifica
todavía. El desglose por tipo de evento y horizonte sí está implementado y
probado.

### Un riesgo real de scikit-learn con datos desequilibrados

`CalibratedClassifierCV` con un `FrozenEstimator` (scikit-learn ≥ 1.6, la
sustitución moderna del antiguo `cv="prefit"`) sigue necesitando una validación
cruzada interna para ajustar el calibrador — a diferencia del comportamiento
histórico de `cv="prefit"`, que calibraba directamente sobre toda la ventana de
calibración sin dividirla. Con el desequilibrio real de KXBTC, exigir el valor
por defecto (5 pliegues internos, cada uno con al menos 5 observaciones de la
clase minoritaria) no es realista dentro de una sola ventana de calibración
razonable. Se usa `cv=2` explícitamente
(`app/ml/training_service.py::_CALIBRATION_CV_FOLDS`), y cualquier pliegue cuya
ventana de entrenamiento o calibración no tenga al menos 2 observaciones de
cada clase se descarta (no se fuerza un ajuste con una sola clase presente, que
lanzaría una excepción).

## Modelos (sección 21)

- **Referencias mínimas**: probabilidad implícita del mercado y frecuencia
  histórica por segmento (ambas arriba, en `app/ml/baselines.py`). El baseline
  conceptual de paredes (`wall_pressure_baseline.py`, fase 5) no se puede
  usar como comparador aquí porque depende del libro de órdenes en vivo, no
  reconstruible históricamente (ver arriba) — sigue existiendo como
  comparador dentro de `FeatureVector` en producción.
- **Modelo principal**: regresión logística calibrada
  (`logistic_regression_calibrated`) — imputación por mediana +
  estandarización + `LogisticRegression(class_weight="balanced")`, calibrada
  con `CalibratedClassifierCV(method="sigmoid")`.
- **Retador**: `HistGradientBoostingClassifier` (sección 21.2) — tolera valores
  faltantes de forma nativa, así que no pasa por el paso de imputación.
- No se introdujeron redes neuronales, conforme a la sección 21.3.

## Campeón y retador (sección 24, `app/repositories/model_registry_repository.py`)

Un candidato solo se promueve a campeón (`decide_promotion`,
`app/ml/training_service.py`) si:

1. El conjunto de datos completo tiene al menos `MIN_PROMOTION_SAMPLE` (30)
   observaciones.
2. Se pudo calcular un Brier score agregado (al menos un pliegue walk-forward
   válido).
3. Mejora al Brier score de la probabilidad implícita del mercado.
4. Mejora al Brier score del campeón actual, si existe uno.
5. Es razonablemente estable entre pliegues (la desviación estándar entre
   pliegues no supera a la media).

Ninguna métrica aislada basta por sí sola. El registro (`trained_models`)
nunca borra una fila: un modelo retirado queda como `RETIRED`, disponible para
una reversión inmediata (`ModelRegistryRepository.rollback_to`) sin
reentrenar nada — la reversión es una operación de la fase 9, pero el
mecanismo ya existe desde esta fase.

## Cómo se usa un campeón en producción

`app/ml/champion_model.py::load_champion_model` consulta el registro, carga el
artefacto de `joblib` correspondiente (una sola vez por invocación, antes de
construir `DecisionOrchestrator` — nunca dentro de `predict`, que debe seguir
siendo síncrono para cumplir `ChampionModelPort`), y construye un
`ChampionRegistryModel`. Si no hay ningún modelo `CHAMPION` registrado
todavía, o si el archivo del artefacto no existe, se devuelve `NoChampionModel()`
— el mismo comportamiento honesto de la fase 6, sin ningún caso especial
adicional. La incertidumbre reportada combina el error de calibración medio
del modelo con una penalización proporcional a cuántas variables faltan en la
predicción concreta — una aproximación razonable a la sección 21.4, no la
combinación completa de las cinco señales que menciona (dispersión entre
modelos, variación por remuestreo, etc., que requerirían mantener varios
modelos candidatos en producción simultáneamente).

## Cómo entrenar (`scripts/train_model.py`)

```bash
cd backend
./.venv/Scripts/python -m scripts.train_model --lookback-hours 96 --limit-markets 2500
```

Nunca se ejecuta automáticamente en el planificador de tareas — el
reentrenamiento controlado (cuándo y con qué disparador volver a ejecutar
esto) es una decisión deliberada de la fase 9, no algo que este script decida
por sí solo. `--dry-run` entrena y evalúa sin registrar nada, útil para
inspeccionar métricas antes de comprometerse a promover un modelo.

## Verificación en vivo contra producción real

Antes de escribir el pipeline, se verificaron contra la API pública real de
Kalshi: la cantidad de historial de mercados liquidados disponible (miles a lo
largo de varios días), la forma exacta de la respuesta de velas
(`GET .../candlesticks`, precios SÍ/NO por minuto), y — el hallazgo más
importante — la distribución real y muy desequilibrada de resultados y de
probabilidad implícita de mercado entre los mercados de KXBTC, que motivó
directamente el diseño del filtro por banda de probabilidad descrito arriba.

Se ejecutó el pipeline de construcción de conjunto de datos contra producción
real repetidamente durante el desarrollo, encontrando y corrigiendo tres
problemas reales en el proceso:

1. `asyncio.gather` sin manejo de excepciones por tarea: un solo mercado que
   agotara los reintentos ante un `429 Too Many Requests` de Kalshi
   descartaba todo el lote recolectado hasta ese momento. Corregido para que
   cada mercado fallido se registre en `last_build_failures` y no bloquee a
   los demás — mismo principio que `OutcomeResolver` (fase 7) y
   `_kalshi_snapshots_body` (fase 4).
2. Concurrencia real contra la API pública de Kalshi: una concurrencia de 8
   solicitudes simultáneas provoca respuestas 429 de forma consistente.
   Se añadió reintento con retroceso exponencial (`_with_retry`) y se redujo
   la concurrencia por defecto a 3.
3. Sin ninguna señal de avance, un proceso de varios minutos contra APIs
   reales es indistinguible de un proceso colgado. Se agregó un parámetro
   `on_progress` a `DatasetBuilder.build`, usado por `scripts/train_model.py`
   para imprimir el avance cada 50 mercados procesados.

### Ejecución real completa de `scripts/train_model.py`

Se ejecutó el script completo (sin `--dry-run`) contra producción real:
`--lookback-hours 72 --limit-markets 1500 --train-size 25 --calibration-size 10
--evaluation-size 10`. Resultado: **1500 mercados listados, 90 ejemplos
retenidos tras el filtro de banda de probabilidad `[0.03, 0.97]` (8 SÍ / 82
NO)** — una tasa de retención de aproximadamente el 6 %, consistente con el
hallazgo de que la gran mayoría de los mercados de KXBTC ya son obvios en el
instante de la decisión.

Con solo 90 ejemplos y una proporción de SÍ tan baja, ningún pliegue
walk-forward (ventanas de 25/10/10) tuvo casualmente al menos 2 observaciones
de la clase minoritaria tanto en su ventana de entrenamiento como en la de
calibración — así que `train_and_evaluate` devolvió honestamente `None` para
ambos algoritmos, con el motivo `"No hay suficientes ejemplos para un solo
pliegue walk-forward completo."` registrado en `training_runs` (estado
`INSUFFICIENT_DATA`), y **ningún modelo se registró ni se promovió** —
`trained_models` queda vacía. Se verificó con una consulta directa que
`app.ml.champion_model.load_champion_model` sigue devolviendo `NoChampionModel()`
tras esta ejecución, exactamente el comportamiento honesto esperado (sección
51: "experiencia sin modelo aprobado").

Esto no es una falla del pipeline: es el comportamiento correcto y esperado
con la cantidad de datos disponible hoy. La sección 24 exige suficientes
observaciones y estabilidad entre pliegues antes de promover cualquier
candidato — un sistema recién puesto en marcha, con solo unos días de
mercados liquidados y una tasa de eventos "SÍ" de un solo dígito porcentual,
no tiene todavía evidencia suficiente para validar un modelo con confianza, y
KalshiGuard lo declara así en vez de forzar una promoción prematura. A medida
que se acumule más historial real (`OUTCOME_RESOLUTION_SECONDS` sigue
resolviendo mercados en producción, fase 7), volver a ejecutar
`scripts/train_model.py` con una ventana histórica mayor debería producir
walk-forward folds con suficiente diversidad de clase.
