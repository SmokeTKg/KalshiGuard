# Deriva (fase 9)

Documenta `backend/app/services/drift_detection_service.py`,
`backend/app/models/drift_event.py` y
`backend/app/repositories/drift_event_repository.py`. Implementa la sección
25 de la especificación. Para cómo la deriva afecta la operación diaria del sistema
(reentrenamiento, reversión, alertas), ver [`docs/OPERACION.md`](OPERACION.md).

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

`DriftDetectionService.assess` calcula las cuatro señales y se queda con la
más severa (`_worst`) como resultado global.

**Simplificación documentada**: distribución de variables, volatilidad,
liquidez, diferenciales, dispersión entre modelos y latencia (también
listadas en la sección 25) no se implementan todavía como señales de deriva
formales — requerirían mantener una serie histórica propia de esas métricas
que hoy no se persiste (por ejemplo, guardar la distribución completa de cada
variable de entrenamiento para comparar contra la distribución en vivo, algo
que `TrainedModel.metrics` no almacena hoy). Quedan como una extensión futura
razonable, no como un vacío oculto.

## Persistencia (`drift_events`)

Cada señal con severidad distinta de `NONE` se persiste en `drift_events` (una
fila por señal por ciclo de decisión, igual de verboso que `AuditEvent` ya
existente desde la fase 4 — no se deduplica, es un registro de auditoría, no
un contador).

## Verificación en vivo contra producción real

Se ejecutó el backend completo con el planificador activo (incluida la tarea
de deriva dentro de `decision_cycle`) contra producción real. Se observó el
ciclo completo esperado:

1. Al arrancar, con 0 mercados descubiertos todavía, `MARKET_FREQUENCY` marcó
   `SEVERE` honestamente (cero mercados abiertos es una señal real, no un
   caso de "sin datos") — `GET /system/status` reportó
   `"CAMBIO IMPORTANTE DETECTADO"` y se registraron las filas correspondientes
   en `drift_events`.
2. Tras el primer ciclo de `market_discovery` (130+ mercados descubiertos), la
   señal `MARKET_FREQUENCY` volvió a `NONE` y `GET /system/status` mostró
   honestamente `"SIN CAMBIOS RELEVANTES"`.
3. El frontend, verificado en el navegador contra este backend en vivo,
   mostró correctamente la línea "Estado del modelo frente a lo habitual: SIN
   CAMBIOS RELEVANTES" en la sección "Estado del sistema".

## Lo que deliberadamente no existe todavía

- Distribución de variables, volatilidad, liquidez, diferenciales, dispersión
  entre modelos y latencia como señales de deriva formales (ver arriba).
- Alertas externas (correo, Slack, etc.): "alertas internas" se implementó
  como registro persistido (`drift_events`) y visibilidad en
  `GET /system/status`/el frontend, no como notificación push a un canal
  externo — no hay ningún canal de ese tipo configurado en el proyecto.
