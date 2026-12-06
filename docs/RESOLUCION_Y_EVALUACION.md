# Resolución y evaluación (fase 7)

Documenta `backend/app/services/outcome_resolver.py`,
`app/domain/outcome_classification.py`, `app/services/evaluation_metrics_service.py`,
y las extensiones de `api/decisions.py` para el historial y las métricas.
Implementa las secciones 14.13, 31 y 38 de la especificación.

## Principio de diseño: la fuente de verdad es Kalshi, nunca Binance

La sección 31 es explícita: no se puede usar el movimiento de precio de Binance
como sustituto del resultado oficial de un mercado de Kalshi. `OutcomeResolver`
solo conoce `KalshiClient.get_market` — el mismo endpoint público usado en el
resto del sistema — y nunca recibe una referencia a `BinanceClient`.

## `OutcomeResolver`

1. `MarketRepository.list_closed_with_unresolved_decisions(before)` encuentra
   mercados cuyo `close_time` ya pasó y que tienen al menos un `DecisionRecord`
   con `resolved=False`. Filtra por `close_time`, deliberadamente **no** por
   `Market.status`: `MarketDiscoveryService.discover_and_store` se llama con
   `status="open"` (`IngestionJobs._market_discovery_body`), así que un mercado
   ya guardado nunca transiciona su `Market.status` a `CLOSED`/`RESOLVED` en
   nuestra base de datos — Kalshi simplemente deja de devolverlo en esa
   consulta filtrada una vez cierra. `close_time`, en cambio, se actualiza en
   cada ciclo de `market_discovery` mientras el mercado siga apareciendo en la
   respuesta, y no cambia después — es la fuente confiable para esta pregunta.
2. Para cada mercado candidato, `KalshiClient.get_market(ticker)` trae el
   estado actual. Solo se acepta un resultado cuando `status == "finalized"` y
   `result` es `"yes"` o `"no"` (verificado contra producción real el
   2026-07-22: `GET /markets?series_ticker=KXBTC&status=settled` devuelve
   mercados con `status: "finalized"` en el cuerpo de la respuesta — nótese que
   el valor de **consulta** `status=settled` no es el mismo texto que el valor
   de **respuesta** `"finalized"`, una inconsistencia real de la API de Kalshi
   que hay que tener presente al leer o escribir código nuevo aquí).
3. Cualquier otro estado (`"active"`, `"closed"` sin resultado todavía, etc.)
   se trata como "todavía no es definitivo" y simplemente no se toca en esta
   ejecución — la siguiente ejecución periódica (`outcome_resolution`, cada
   `OUTCOME_RESOLUTION_SECONDS`) lo vuelve a intentar. No hay lógica de
   reintento adicional porque no hace falta: reintentar es simplemente "no
   hacer nada especial y dejar que el ciclo normal vuelva a pasar por aquí".
4. Un mercado que falla (error de red, respuesta inesperada) se registra en la
   lista de errores del resumen de la ejecución y no bloquea la resolución de
   los demás mercados de ese mismo ciclo — mismo patrón que
   `_kalshi_snapshots_body` en la fase 4.
5. Cada mercado resuelto se confirma (`commit`) individualmente, no al final de
   todo el lote, por la misma razón de la fase 4/5 (evitar mantener una
   transacción de escritura larga mientras se hacen llamadas de red
   secuenciales).

## Clasificación del resultado (`classify_resolution`)

Función pura en `app/domain/outcome_classification.py`. Compara
`favored_side` (el lado SÍ/NO que la decisión favoreció) contra
`official_outcome` (el lado SÍ/NO en el que Kalshi liquidó el mercado) —
**nunca** `direction` (SUBE/BAJA), porque Kalshi liquida en términos de SÍ/NO,
no de dirección de precio; la traducción dirección→lado (fase 2, sección 8) ya
ocurrió antes y no hace falta repetirla aquí.

| `outcome` de la decisión | `favored_side` | Resultado |
|---|---|---|
| Sin resultado oficial todavía | — | `PENDING` |
| `NO_TRADE` / `FALTAN DATOS` / `MERCADO NO COMPATIBLE` / `VALIDACIÓN EN CURSO` | — | `ABSTENTION` |
| `SUBE` / `BAJA` | coincide con `official_outcome` | `HIT` |
| `SUBE` / `BAJA` | no coincide | `MISS` |

`ABSTENTION` es un resultado propio, no un caso especial de `MISS`: una
decisión que nunca afirmó una dirección no puede haber "fallado" frente al
resultado oficial. Se persiste en `decision_records.resolution_status`
(migración `703bdfe23178`), con `PENDING` como valor por defecto desde la
creación del registro — así que filtrar por estado en `GET /decisions/history`
es un `WHERE` sobre una columna indexada, no un recorrido de todo el historial
en Python.

## Métricas de evaluación (`EvaluationMetricsService`, sección 14.13)

Calculadas sobre una lista de `DecisionRecord` ya resueltos, sin acceso a base
de datos (función pura sobre datos ya cargados, como los módulos de la fase 5):

- **Tamaño de muestra, aciertos, incorrectas, abstenciones**: siempre
  calculables con los datos de hoy.
- **Precisión de señales** (`hit_rate`): `aciertos / (aciertos + incorrectas)`.
  `None` si nunca hubo una señal direccional real (que es el estado actual del
  sistema completo, honestamente).
- **Tasa de abstención** y **cobertura**: siempre calculables sobre cualquier
  muestra resuelta no vacía.
- **Brier score, pérdida logarítmica, error de calibración**: requieren una
  `probability_estimated` real. `NoChampionModel` (fase 6) nunca produce una,
  así que estas tres métricas son honestamente `None` sobre datos reales hasta
  la fase 8 — pero están implementadas y probadas con valores calculados a
  mano (`tests/test_evaluation_metrics_service.py`), listas para cuando eso
  cambie. El error de calibración además exige un mínimo de
  `MIN_CALIBRATION_SAMPLE` (10) observaciones con probabilidad antes de
  reportar nada: una calibración "precisa" sobre 2 o 3 observaciones no es
  información, es ruido disfrazado de número.

Ninguna métrica se muestra nunca sin su tamaño de muestra — tanto
`GET /decisions/metrics` como `PaginaHistorial.tsx` siempre presentan
`tamaño_muestra`/`tamaño_muestra` junto a cualquier tasa o puntaje, y muestran
"Sin datos suficientes todavía" en vez de un número cuando la muestra es 0.

## Historial (`GET /decisions/history`, sección 38)

Antes de esta fase, el endpoint exigía elegir un mercado (o auto-seleccionaba
uno) y devolvía solo sus decisiones. Ahora cubre todos los mercados por
defecto — una página de historial real, no una vista de un solo mercado — con
`market_id` como uno más de varios filtros opcionales (`estado`, `desde`,
`hasta`) y paginación (`limit`/`offset`). El frontend (`PaginaHistorial.tsx`)
muestra fecha, mercado, decisión, ambas probabilidades, resultado oficial,
estado y modelo, sin ningún color o énfasis visual que celebre un acierto o
esconda un error (sección 38: "evita celebrar aciertos o esconder errores").

## Verificación en vivo contra producción real

Antes de escribir `OutcomeResolver`, se consultó la API pública real de Kalshi
para mercados de BTC ya liquidados
(`GET /markets?series_ticker=KXBTC&status=settled`) y se confirmaron los
valores exactos de los campos `status` (`"finalized"`) y `result`
(`"yes"`/`"no"`) — el código se escribió contra esos valores reales, no contra
una suposición de lo que "debería" devolver la API.

Con el backend completo corriendo en vivo contra producción durante varios
minutos, la tarea `outcome_resolution` se ejecutó en cada ciclo de 120s sin
ningún error contra el `KalshiClient` real, reportando honestamente
`markets_checked: 0` porque ninguno de los 200 mercados de BTC descubiertos en
esa ventana de prueba había cerrado todavía (son mercados horarios; esperar un
cierre real habría exigido dejar el proceso corriendo una hora completa). Para
confirmar el camino completo sin esperar tanto, se adelantó manualmente el
`close_time` de un mercado real en la base de datos para simular un cierre —
el siguiente ciclo de `market_discovery` lo sobrescribió de vuelta al valor
real obtenido de Kalshi en menos de un minuto, confirmando en vivo que el
sistema mantiene `close_time` sincronizado con la fuente oficial en cada
ciclo, y explicando por qué no se puede confiar en un valor local que no se
recalcule constantemente. La lógica completa de resolución (incluidos los
casos `HIT`/`MISS`/`ABSTENTION` y el manejo de errores parciales) está
verificada con pruebas de integración que usan `httpx.MockTransport` con los
valores reales de campo confirmados arriba
(`tests/test_outcome_resolver.py`).

El frontend, verificado en el navegador contra este backend en vivo, mostró la
tabla de historial con datos reales y el filtro por estado funcionando de
punta a punta.

## Lo que deliberadamente no existe todavía

- Cualquier señal `HIT`/`MISS` real con datos de producción: depende de que
  algún mercado real haya cerrado y de que exista al menos una decisión
  `SUBE`/`BAJA` genuina, que a su vez depende de un modelo real (fase 8).
- Persistencia de `evaluation_metrics` como tabla propia (sección 14.13): se
  calcula sobre la marcha a partir de `decision_records` porque el volumen
  actual no lo justifica; se reconsiderará si el volumen de datos lo exige.
- "Estabilidad" como métrica formal (mencionada en la sección 14.13): es un
  concepto de deriva a lo largo del tiempo, más propio de la fase 9.
