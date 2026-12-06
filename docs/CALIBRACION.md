# Calibración (fase 8)

Cómo se ajusta una probabilidad cruda a una probabilidad honesta, y cómo se
traduce eso en la incertidumbre que ve el usuario. Para el resto del pipeline
de entrenamiento, ver [`docs/ENTRENAMIENTO.md`](ENTRENAMIENTO.md) y
[`docs/VALIDACION_MODELOS.md`](VALIDACION_MODELOS.md).

## Por qué calibrar

Un clasificador entrenado con `class_weight="balanced"` (necesario, ver
`docs/VALIDACION_MODELOS.md`, para no colapsar en "predecir siempre NO" dado
el desequilibrio real de KXBTC) deja de reflejar la tasa base real de la
clase positiva en sus probabilidades crudas. La calibración corrige eso
**después** de reponderar, ajustando la probabilidad final sobre las
etiquetas reales sin reponderar, para que un valor de "0.7" reportado
signifique de verdad "más o menos el 70 % de las veces esto termina en SÍ" —
sección 21.4 de la especificación.

## Implementación (`app/ml/training_service.py`)

```python
CalibratedClassifierCV(FrozenEstimator(estimator), method="sigmoid", cv=2)
```

- **`FrozenEstimator`**: reemplazo moderno de `cv="prefit"` (eliminado en
  scikit-learn ≥ 1.6). Envuelve un estimador ya entrenado sobre la ventana de
  entrenamiento del pliegue, para que `CalibratedClassifierCV` no lo
  reentrene desde cero.
- **`method="sigmoid"`**: calibración de Platt — apropiada para conjuntos de
  datos pequeños (el caso real de KXBTC), a diferencia de la calibración
  isotónica, que necesita más datos para no sobreajustar.
- **`cv=2`** (`_CALIBRATION_CV_FOLDS`): a diferencia del antiguo
  `cv="prefit"`, `FrozenEstimator` todavía necesita una validación cruzada
  interna para ajustar el calibrador, no calibra directamente sobre toda la
  ventana. El valor por defecto de scikit-learn (5 pliegues, cada uno con al
  menos 5 observaciones de la clase minoritaria) no es realista con el
  desequilibrio real de KXBTC — se usa el mínimo posible. Cualquier pliegue
  walk-forward cuya ventana de entrenamiento o calibración no tenga al menos
  2 observaciones de cada clase se descarta explícitamente
  (`_has_both_classes`), en vez de forzar un ajuste que lanzaría una
  excepción.

## Métricas de calibración (`app/domain/probability_metrics.py`)

Compartidas entre la validación de entrenamiento (`training_service.py`) y la
evaluación de producción (`EvaluationMetricsService`, fase 7) — la misma
fórmula mide "qué tan calibrado estuvo el modelo" tanto en el pasado
walk-forward como en las decisiones reales ya resueltas:

- **Brier score**: error cuadrático medio entre la probabilidad predicha y el
  resultado real (0/1). Menor es mejor.
- **Pérdida logarítmica**: penaliza con más fuerza una probabilidad muy
  confiada que resultó incorrecta.
- **Error de calibración**: diferencia entre la probabilidad promedio
  predicha y la tasa de acierto real observada, por cubeta de probabilidad.

## Incertidumbre en producción (`ChampionRegistryModel.predict`, `app/ml/champion_model.py`)

La incertidumbre reportada junto a cada probabilidad combina dos señales:

1. **`base_uncertainty`**: el error de calibración medio (o, si no está
   disponible, la desviación estándar del Brier score entre pliegues) del
   modelo campeón, calculado una vez al entrenar.
2. **Penalización por variables faltantes**: `missing_fraction × 0.3`, sumada
   a la base, acotada entre 0.05 y 0.5. Una solicitud de predicción con
   variables faltantes (por ejemplo, el libro de Binance no sincronizado a
   tiempo) recibe una incertidumbre más amplia, nunca una probabilidad
   presentada como igual de confiable que con datos completos.

Esta penalización solo funciona en la práctica porque el modelo principal
imputa valores faltantes (`SimpleImputer`, ver `docs/ENTRENAMIENTO.md`) antes
de predecir — sin esa imputación, una variable faltante (`NaN`) haría que
`predict_proba` fallara en vez de degradar la confianza de forma controlada.
`HistGradientBoostingClassifier` tolera `NaN` de forma nativa y no necesita
este paso.

Esta es una aproximación razonable a la sección 21.4, no la combinación
completa de las cinco señales que menciona (dispersión entre modelos,
variación por remuestreo, etc.), que requerirían mantener varios modelos
candidatos en producción simultáneamente — ver la simplificación documentada
en `docs/VALIDACION_MODELOS.md`.

## Deriva de calibración

Una calibración que se degrada con el tiempo (el Brier score reciente empeora
frente al del campeón al entrenarse) es una de las cuatro señales de deriva
detectadas en producción — ver [`docs/DERIVA.md`](DERIVA.md).
