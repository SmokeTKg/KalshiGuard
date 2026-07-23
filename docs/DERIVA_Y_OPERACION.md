# Deriva y operación (fase 9)

Documenta `backend/app/services/drift_detection_service.py`,
`backend/app/models/drift_event.py`, `backend/app/repositories/drift_event_repository.py`,
`backend/scripts/rollback_model.py`, y las integraciones en
`RiskAssessmentService`, `DecisionOrchestrator`, `training_service.py` y
`GET /system/status`. Implementa la sección 25 del megaprompt y el bloque
"Monitoreo. Reentrenamiento controlado. Reversión. Alertas internas. Estado."
de la sección 68.

## Señales de deriva observadas (`DriftDetectionService`)

La sección 25 lista once señales posibles. `DriftDetectionService` implementa
honestamente las cuatro que se pueden calcular hoy con datos ya persistidos,
sin inventar una serie histórica que no existe:

1. **Calibración reciente**: Brier score de las decisiones resueltas
   recientes (`EvaluationMetricsService`, fase 7) comparado contra el Brier
   score del campeón vigente en el momento de su entrenamiento (fase 8). Solo
   se evalúa si hay un campeón registrado y suficientes observaciones
   recientes con probabilidad real.
2. **Tasa de abstención**: proporción de decisiones `ABSTENTION`
   (`ResolutionStatus`, fase 7) en una ventana reciente
   (`DRIFT_RECENT_WINDOW_DAYS`, 3 días por defecto) comparada contra una
   ventana base más larga (`DRIFT_BASELINE_WINDOW_DAYS`, 30 días).
3. **Calidad de datos**: proporción de decisiones con calidad `INSUFICIENTE`
   reciente comparada contra la misma ventana base.
4. **Frecuencia de mercados**: cuántos mercados abiertos y compatibles
   existen ahora mismo, comparado contra un mínimo esperado configurable
   (`DRIFT_MIN_EXPECTED_OPEN_MARKETS`, 20 por defecto) — una caída brusca
   suele indicar un problema real de ingesta (Kalshi no responde, un cambio
   de formato de la API), no necesariamente deriva estadística del modelo.

Cada comparación de ventanas exige una muestra mínima
(`DRIFT_MIN_SAMPLE_SIZE`, 10 por defecto) en ambas ventanas antes de
arriesgar una severidad — con menos, se reporta `NONE` honestamente ("sin
datos suficientes"), nunca una deriva inventada sobre un puñado de
observaciones (mismo principio que `EvaluationMetricsService` y
`app/domain/probability_metrics.py`, fases 7 y 8).

**Simplificación documentada**: distribución de variables, volatilidad,
liquidez, diferenciales, dispersión entre modelos y latencia (también
listadas en la sección 25) no se implementan todavía como señales de deriva
formales — requerirían mantener una serie histórica propia de esas métricas
que hoy no se persiste (por ejemplo, guardar la distribución completa de cada
variable de entrenamiento para comparar contra la distribución en vivo, algo
que `TrainedModel.metrics` no almacena hoy). Quedan como una extensión futura
razonable, no como un vacío oculto.

## Efectos de la deriva (sección 25)

- **"Bloquea señales si el riesgo es alto"**: `RiskFactors` (fase 6) ahora
  incluye `drift_severity`. `RiskAssessmentService.assess` mapea
  `DriftSeverity.SEVERE` directamente a riesgo `ALTO` (motivo
  `DRIFT_DETECTED`) y `DriftSeverity.MINOR` a un motivo de riesgo `MEDIO`
  (`MINOR_DRIFT_DETECTED`). Esto reutiliza la regla ya existente desde la
  fase 6 de que un riesgo `ALTO` siempre termina en `NO OPERAR`
  (`DecisionEngine`) — no hizo falta ninguna rama nueva en el motor de
  decisión.
- **"Eleva la incertidumbre"**: una deriva `MINOR` sube el riesgo a `MEDIO`
  sin bloquear la señal, un aumento de cautela proporcional a la severidad.
- **"No promociones modelos"**: `decide_promotion`
  (`app/ml/training_service.py`, fase 8) acepta un `drift_severity` opcional;
  con deriva `SEVERE` rechaza cualquier candidato de inmediato, sin importar
  sus métricas — evaluar un modelo nuevo sobre un sistema que ya se sabe
  inestable no aporta una comparación confiable. `scripts/train_model.py`
  calcula la deriva una sola vez al inicio de la ejecución y la aplica a
  ambos algoritmos.
- **"Registra la causa"**: cada señal con severidad distinta de `NONE` se
  persiste en `drift_events` (una fila por señal por ciclo de decisión, igual
  de verboso que `AuditEvent` ya existente desde la fase 4 — no se
  deduplica, es un registro de auditoría, no un contador).
- **"Muestra un mensaje simple en español"**: `GET /system/status` incluye
  ahora un campo `deriva` (`"SIN CAMBIOS RELEVANTES"` /
  `"CAMBIO LEVE DETECTADO"` / `"CAMBIO IMPORTANTE DETECTADO"`), mostrado en
  la sección "Estado del sistema" del frontend.

## Reentrenamiento controlado

`scripts/train_model.py` (fase 8) sigue siendo la única forma de entrenar —
deliberadamente **no** se ejecuta en el planificador de tareas periódicas.
Esta fase no automatiza cuándo reentrenar (eso exigiría una política de
disparo que la sección 68 no detalla); en su lugar, calcula y muestra la
deriva actual al inicio de cada ejecución del script, para que quien decide
reentrenar tenga la misma información honesta que vería en
`GET /system/status` antes de decidir hacerlo.

## Reversión (`scripts/rollback_model.py`)

El mecanismo de reversión inmediata ya existía desde la fase 8
(`ModelRegistryRepository.rollback_to`): retira al campeón actual y vuelve a
promover una versión anterior ya registrada, sin reentrenar nada. Esta fase
lo expone como un comando controlado:

```bash
cd backend
./.venv/Scripts/python -m scripts.rollback_model --list
./.venv/Scripts/python -m scripts.rollback_model --to <version>
```

Deliberadamente manual: quien opera el sistema decide cuándo revertir (por
ejemplo, tras ver una señal de deriva de calibración persistente), nunca se
dispara solo.

## Verificación en vivo contra producción real

Se ejecutó el backend completo con el planificador activo (incluida la nueva
tarea de deriva dentro de `decision_cycle`) contra producción real. Se
observó el ciclo completo esperado:

1. Al arrancar, con 0 mercados descubiertos todavía, `MARKET_FREQUENCY`
   marcó `SEVERE` honestamente (cero mercados abiertos es una señal real, no
   un caso de "sin datos") — `GET /system/status` reportó
   `"CAMBIO IMPORTANTE DETECTADO"` y se registraron las filas
   correspondientes en `drift_events`.
2. Tras el primer ciclo de `market_discovery` (130+ mercados descubiertos),
   la señal `MARKET_FREQUENCY` volvió a `NONE` y `GET /system/status` mostró
   honestamente `"SIN CAMBIOS RELEVANTES"`.
3. El frontend, verificado en el navegador contra este backend en vivo,
   mostró correctamente la línea "Estado del modelo frente a lo habitual:
   SIN CAMBIOS RELEVANTES" en la sección "Estado del sistema".

No se observó ningún error ni traza en el registro estructurado durante toda
la verificación — la integración de `drift_severity` en
`RiskAssessmentService`/`DecisionOrchestrator` no introdujo ninguna
regresión sobre el camino de decisión ya construido en fases anteriores.

## Lo que deliberadamente no existe todavía

- Distribución de variables, volatilidad, liquidez, diferenciales, dispersión
  entre modelos y latencia como señales de deriva formales (ver arriba).
- Una política automática de "cuándo reentrenar" — el script muestra la
  deriva actual, pero decidir reentrenar sigue siendo una decisión humana.
- Alertas externas (correo, Slack, etc.): "alertas internas" se implementó
  como registro persistido (`drift_events`) y visibilidad en
  `GET /system/status`/el frontend, no como notificación push a un canal
  externo — no hay ningún canal de ese tipo configurado en el proyecto.
