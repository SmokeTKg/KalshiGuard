# Modelo de decisión (fase 6)

Documenta `backend/app/services/probability_service.py`, `market_probability_service.py`, `risk_assessment_service.py`, `decision_engine.py` y `decision_orchestrator.py`, además de `presentation/decision_presentation_service.py` y `presentation/reason_texts.py`. Implementa las secciones 24, 27, 29 y 32 de la especificación.

## Principio de diseño: sin modelo, ninguna señal

Hasta la fase 8 no existe ningún modelo entrenado. `NoChampionModel` (la única implementación de `ChampionModelPort` hoy) siempre devuelve `None`. `ProbabilityService.assess` traduce eso honestamente en `ProbabilityAssessment(available=False, warnings=("NO_CHAMPION_MODEL",))` — nunca inventa una probabilidad para poder mostrar algo. `DecisionEngine` trata la ausencia de modelo como una rama explícita que produce `VALIDACIÓN EN CURSO`, no como un valor por defecto que se cuela silenciosamente en el cálculo de ventaja.

## Probabilidad estimada (`ProbabilityService`)

- `ModelPrediction`: forma cerrada de lo que devolvería un campeón real (probabilidad, intervalo, versión).
- `ChampionModelPort`: protocolo que cualquier modelo futuro (fase 8) debe implementar; el resto del sistema solo conoce esta interfaz, nunca un modelo concreto.
- `ProbabilityService.assess(features)`: si el puerto devuelve `None`, `available=False`; si devuelve una predicción, calcula la probabilidad complementaria y expone el intervalo tal cual, sin redondear (el redondeo es responsabilidad exclusiva de la presentación).

## Probabilidad de mercado y ventaja (`MarketProbabilityService`, sección 27)

- Probabilidad de mercado = punto medio de Kalshi (`(yes_bid + yes_ask) / 2`).
- Coste efectivo = `yes_ask` para el lado SÍ, `no_ask` para el lado NO — deliberadamente el precio de compra, no el punto medio, porque es el precio que realmente se pagaría.
- `compute_edge(probabilidad_modelo, coste_efectivo, margen_incertidumbre) = probabilidad_modelo - coste_efectivo - margen_incertidumbre` (sección 27, fórmula exacta).
- Si la profundidad es baja o el diferencial es amplio, la cotización se marca `unreliable=True` con el motivo correspondiente (`LOW_DEPTH`/`WIDE_SPREAD`); el motor de decisión trata eso como bloqueante, no como una advertencia decorativa.

## Riesgo (`RiskAssessmentService`, sección 24)

`ALTO` si: el mercado es incompatible, la calidad de datos es insuficiente, queda muy poco tiempo para el cierre, o la incertidumbre del modelo es alta.
`MEDIO` si: el horizonte es muy largo, el régimen de volatilidad está elevado, la calidad es aceptable (no buena), o el modelo y el mercado están en desacuerdo.
`BAJO` en cualquier otro caso.

## El motor de decisión (`DecisionEngine`, sección 29)

Cadena ordenada de retornos tempranos — cada paso puede terminar el cálculo antes de llegar al siguiente:

1. **Compatibilidad** → `MERCADO NO COMPATIBLE` si el intérprete de mercados (fase 2) marcó el mercado como no compatible.
2. **Mercado abierto** → `NO OPERAR` (`MARKET_CLOSED`) si el mercado no está `ABIERTO`.
3. **Calidad de datos** → `FALTAN DATOS` si `DataQualityService` (fase 4) marcó `INSUFICIENTE`.
4. **Modelo disponible** → `VALIDACIÓN EN CURSO` (`NO_CHAMPION_MODEL`) si no hay predicción del modelo. Esta es la rama que se ejecuta siempre hoy, porque `NoChampionModel` nunca predice.
5. **Riesgo** → `NO OPERAR` si el riesgo calculado es `ALTO`.
6. **Incertidumbre** → `NO OPERAR` si la incertidumbre del modelo supera el máximo configurado.
7. **Fiabilidad del precio de mercado** → `NO OPERAR` si `MarketProbabilityService` marcó la cotización como no confiable.
8. **Ventaja suficiente** → se calculan `edge_yes` y `edge_no` con `compute_edge`; si ninguno supera `min_edge_points` (configurable), `NO OPERAR` (`INSUFFICIENT_EDGE`).
9. **Traducción dirección/lado** → el lado ganador se traduce a `SUBE`/`BAJA` vía `market.favorable_direction_yes/no` (fase 2, sección 8); si el mercado no tiene una dirección favorable traducible (mercados de rango puro), `NO OPERAR` (`UNTRANSLATABLE_DIRECTION`) en vez de adivinar.

Cada rama adjunta uno o más motivos internos en inglés (p. ej. `NO_CHAMPION_MODEL`, `INSUFFICIENT_EDGE`) que `presentation/reason_texts.py` traduce a frases en español antes de que lleguen al usuario — el motor nunca produce texto de usuario directamente.

## De la fila de `Market` a una decisión (`DecisionOrchestrator`)

`DecisionOrchestrator.run_for_market` es el único lugar que sabe cómo encajar todas las piezas:

1. Reconstruye un `NormalizedMarket` desde la fila persistida de `Market` (`normalized_market_from_row`), recalculando `favorable_direction_yes/no` con `domain/direction_translation.py::compute_favorable_directions` en vez de leerlos de una columna — así nunca pueden desincronizarse de los campos (`event_type`/`comparator`) de los que dependen.
2. Reúne la última cotización de Kalshi, los ticks y velas recientes de Binance, y construye el `FeatureVector` (fase 5).
3. Evalúa calidad de datos, probabilidad, probabilidad de mercado y riesgo, y llama a `DecisionEngine.decide`.
4. Persiste un `DecisionRecord` inmutable (tabla `decision_records`, migración `0c50983d4cb8`) con el resultado completo — incluida la versión de variables y un hash de contenido, para poder auditar exactamente qué datos produjeron cada decisión.

La tarea periódica `decision_cycle` (`app/workers/ingestion_jobs.py`, `app/workers/scheduler.py`) ejecuta esto para cada mercado abierto y compatible, en el mismo patrón de "confirmar tras cada mercado" que las demás tareas de ingesta (para no mantener bloqueos de escritura de larga duración).

## De una decisión interna a la respuesta de la API (`DecisionPresentationService`)

Única pieza que produce el contrato JSON de la sección 32 (`mercado`/`resultado`/`probabilidad`/`ventaja`/`riesgo`/`calidad_datos`/`razones`/`actualizado_en`/`aviso`):

- Todo en español (`spanish_dictionary.py`, `reason_texts.py`).
- Porcentajes redondeados con `ROUND_HALF_UP` (sección 55); puntos de ventaja con un `Decimal.quantize` explícito.
- Máximo 3 razones, sin duplicados, y solo las que tienen traducción conocida.
- Nunca expone nombres de variables internas, la versión del modelo, el hash de contenido, ni ningún otro detalle de implementación — eso vive solo en `DecisionRecord`, no en la respuesta HTTP.

## Bug real encontrado por verificación en vivo, no por pruebas unitarias

Las pruebas de `DecisionOrchestrator` usan datos sintéticos donde `provider_timestamp` y `received_timestamp` coinciden, así que nunca habrían revelado esto. Al ejecutar el backend completo contra producción real durante varios minutos, el 100 % de los `decision_records` mostraban `FALTAN DATOS` incluso después de que `market_snapshots` se poblara para los 200 mercados reales. La causa: `DecisionOrchestrator` pasaba `kalshi_snapshot.provider_timestamp` (el campo `updated_time` de Kalshi, que solo cambia cuando el **precio** del mercado se mueve) a `DataQualityService` como si fuera la frescura de nuestro propio sondeo, contra un umbral de 30 segundos. La mayoría de los mercados de rango de BTC de una hora no reprecian cada 30 segundos, así que esto marcaba `STALE_DATA` de forma permanente en mercados perfectamente sanos y recién sondeados. Corregido usando `received_timestamp` (cuándo lo obtuvimos nosotros) en su lugar — la métrica correcta para "¿sigue funcionando nuestro sondeo?", que es la pregunta que `DataQualityService` intenta responder ahí. Verificado en vivo tras la corrección: aparecen los resultados `VALIDACIÓN EN CURSO` esperados en cuanto la calidad de un mercado es `ACEPTABLE`/`BUENA`.

## Lo que deliberadamente no existe todavía

- Cualquier modelo entrenado real (fase 8): `NoChampionModel` es la única implementación de `ChampionModelPort`.
- Resolución de mercados cerrados y evaluación de calibración (fase 7): `attach_resolution` ya existe en el repositorio, pero nada la invoca todavía.
- El scoring de prioridad completo de la sección 53 para elegir qué mercado mostrar por defecto: los endpoints usan una simplificación (el primer mercado abierto y compatible).
