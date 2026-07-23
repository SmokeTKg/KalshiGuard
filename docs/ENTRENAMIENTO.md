# Entrenamiento (fase 8)

Cómo construir un conjunto de datos y entrenar un modelo candidato. Para la
metodología completa de validación (walk-forward, criterios de promoción,
verificación en vivo), ver
[`docs/VALIDACION_MODELOS.md`](VALIDACION_MODELOS.md) — este documento cubre
específicamente la construcción del conjunto de datos y el uso práctico del
script de entrenamiento.

## Qué se etiqueta (sección 20.1)

```text
y_evento = 1 si el resultado oficial de Kalshi es SÍ
y_evento = 0 si el resultado oficial de Kalshi es NO
```

Solo después de la resolución oficial, nunca antes — la misma regla que
`OutcomeResolver` (fase 7).

## Construcción del conjunto (`DatasetBuilder`, `app/ml/dataset.py`)

No toca la base de datos operativa de KalshiGuard: reconstruye ejemplos
históricos reales directamente desde las APIs públicas de Kalshi y Binance,
para cada mercado de la serie `KXBTC` ya liquidado. Reutiliza sin cambios el
mismo `MarketDirectionInterpreter` (fase 2) y el mismo `build_feature_vector`
(fase 5) que usa el sistema en vivo — un ejemplo de entrenamiento es
matemáticamente idéntico a como se habría visto una decisión real en ese
instante.

Solo se entrena sobre `TRAINABLE_FEATURE_KEYS` (`app/ml/feature_keys.py`): el
subconjunto del `FeatureVector` que también se puede reconstruir
históricamente. Las variables derivadas de un libro de órdenes (Kalshi ni
Binance exponen su historial por API pública) quedan fuera — ver el detalle
en `docs/VALIDACION_MODELOS.md`.

`DatasetBuilder.build` acepta un `probability_band` opcional (por defecto
`(0.03, 0.97)` en el script) que filtra a la misma población operativa que el
sistema en vivo consideraría — un hallazgo real, no un ajuste cosmético (ver
`docs/VALIDACION_MODELOS.md` para el porqué).

## Cómo entrenar

```bash
cd backend
./.venv/Scripts/python -m scripts.train_model --lookback-hours 96 --limit-markets 2500
```

Opciones relevantes:

- `--dry-run`: entrena y evalúa sin registrar nada en `trained_models` —
  útil para inspeccionar métricas antes de comprometerse a promover.
- `--train-size` / `--calibration-size` / `--evaluation-size`: tamaño de cada
  ventana walk-forward, en número de ejemplos.

El script imprime el avance cada 50 mercados procesados (`on_progress`) — un
conjunto de datos grande puede tardar varios minutos contra la API pública
real de Kalshi (limitada por control de tasa; ver reintentos en
`app/ml/dataset.py::_with_retry`).

Nunca se ejecuta automáticamente en el planificador de tareas — ver
[`docs/OPERACION.md`](OPERACION.md) para cuándo y por qué reentrenar es
siempre una decisión manual.

## Algoritmos (sección 21, `app/ml/training_service.py::_build_estimator`)

- **Principal**: `logistic_regression_calibrated` — imputación por mediana
  (`SimpleImputer`) + estandarización + `LogisticRegression(class_weight="balanced")`.
  La imputación es la razón por la que este modelo puede predecir en
  producción aunque falte alguna variable en una solicitud concreta (ver
  `docs/CALIBRACION.md`).
- **Retador**: `HistGradientBoostingClassifier` — tolera valores faltantes de
  forma nativa, sin paso de imputación.
- Sin redes neuronales (sección 21.3).

## Promoción a campeón

Ver la lista completa de criterios en la sección "Campeón y retador" de
[`docs/VALIDACION_MODELOS.md`](VALIDACION_MODELOS.md). Resumen: al menos 30 ejemplos, un Brier score walk-forward válido, mejora
sobre la probabilidad implícita de mercado y sobre el campeón actual, y
estabilidad razonable entre pliegues — y, desde la fase 9, sin deriva severa
detectada (`docs/DERIVA.md`).
