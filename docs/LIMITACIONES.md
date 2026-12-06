# Limitaciones conocidas

Se amplía al final de cada fase. Solo describe limitaciones reales del código existente, no limitaciones hipotéticas de funcionalidad futura.

## Kalshi: sin libro de órdenes completo (fase 3)

`GET /markets/{ticker}/orderbook` exige autenticación, y toda la API de WebSocket de Kalshi exige autenticación incluso para datos nominalmente públicos. La sección 9.1 de la especificación prohíbe usar endpoints privados, así que KalshiGuard nunca los usa. En su lugar, usa el mejor precio de compra/venta y su tamaño (`yes_bid_dollars`, `yes_ask_dollars`, `yes_bid_size_fp`, `yes_ask_size_fp`), disponibles en la respuesta pública de `GET /markets`.

**Consecuencia práctica**: las variables de "profundidad total del libro" y "pendiente del libro" (sección 18) no podrán calcularse con múltiples niveles de precio para Kalshi como sí se hará para Binance; se calcularán con la profundidad de un solo nivel (mejor bid/ask). Esto se documentará explícitamente donde corresponda cuando se implementen esas variables (fase 5), y `DataQualityService` (fase 4) deberá tenerlo en cuenta al evaluar la calidad de la señal de liquidez de Kalshi.

## Kalshi: sondeo, no tiempo real

Sin WebSocket disponible, los datos de Kalshi se actualizan por sondeo periódico (`MARKET_REFRESH_SECONDS`), no en tiempo real. Es una limitación aceptable para mercados de Bitcoin de Kalshi (que no cierran en milisegundos), pero significa que `STALE_KALSHI_SECONDS` debe configurarse de forma coherente con el intervalo de sondeo real, no asumir la frescura que sí tiene el stream de Binance.

## Intérprete de reglas basado en heurísticas (fase 2, ver `docs/INTERPRETACION_DE_MERCADOS.md`)

`MarketDirectionInterpreter` prioriza los umbrales estructurados de Kalshi (`strike_type`/`floor_strike`/`cap_strike`) cuando existen, que es el caso observado en todos los mercados reales de la serie `KXBTC` inspeccionados hasta ahora. El análisis de texto libre es un respaldo para cuando esos campos faltan o para otros formatos de mercado no vistos todavía; no ha sido validado contra una muestra amplia de formulaciones reales fuera de esta serie.

## Simplificación de comparadores con igualdad

Kalshi distingue `greater` de `greater_or_equal` (y `less` de `less_or_equal`), pero el dominio de KalshiGuard solo tiene `GREATER_THAN`/`LESS_THAN`. Se tratan como equivalentes bajo el supuesto de que la probabilidad de que el precio de cierre sea exactamente igual al umbral es, en la práctica, cero para un activo continuo como Bitcoin. No se ha observado ningún mercado real con `strike_type` `functional`, `custom` o `structured`; si aparecen, caerán al análisis de texto y probablemente se marcarán `MERCADO NO COMPATIBLE` hasta que se investiguen específicamente.

## Binance: resincronización periódica por REST, no WebSocket continuo (fase 4)

`subscribe_diff_depth` (fase 3) y `ReadOnlyWebSocketClient` existen y están probados, pero el ciclo de ingesta actual (`BinanceIngestionService.refresh_orderbook_snapshot`, fase 4) resincroniza el libro local pidiendo una instantánea REST completa cada `BINANCE_ORDERBOOK_REFRESH_SECONDS`, en vez de mantener una conexión WebSocket abierta de forma continua dentro del proceso de ingesta. Es una simplificación deliberada para esta fase: mantener una conexión WebSocket persistente con reconexión automática dentro de un proceso de larga duración añade complejidad operativa (manejo de desconexiones, backoff, buffering) que no se pudo verificar de forma sostenida en este entorno de desarrollo. Si la latencia de segundos resulta insuficiente para las variables de la fase 5, esto se revisará.

## Sin verificación en Docker

Ver `docs/ARQUITECTURA.md` — Docker no está disponible en este entorno de desarrollo, así que `docker-compose.yml` y los `Dockerfile` no se han ejecutado, solo revisado por inspección.

## Sin modelo entrenado todavía

Actualizado en la fase 10: el pipeline de entrenamiento existe desde la fase 8 (ver `docs/ENTRENAMIENTO.md` y `docs/VALIDACION_MODELOS.md`), pero la única ejecución real hasta ahora (`scripts/train_model.py` contra producción real) no acumuló suficiente historial de resultados como para promover un candidato — ver el detalle en `docs/VALIDACION_MODELOS.md`. Mientras no haya un campeón promovido, la pantalla de decisión muestra `VALIDACIÓN EN CURSO` de forma legítima (sección 51), nunca una probabilidad sin validar.

## `data_quality_events` (sección 14.14): tabla y repositorio sin conectar (fase 10)

`app/models/data_quality_event.py` y `app/repositories/data_quality_repository.py` implementan exactamente el esquema que exige la sección 14.14 (fuente, tipo, severidad, inicio, fin, mensaje, contexto, resuelto), construidos en la fase 4 — pero ningún código los usa: `DataQualityService.assess()` (sección 15, fase 4) es deliberadamente una función pura y sin estado que diagnostica la calidad de un ciclo de decisión concreto y devuelve el resultado directamente a `DecisionOrchestrator`, que lo persiste como parte de `DecisionRecord.data_quality` (un valor por decisión, no un incidente abierto/cerrado independiente).

Conectar de verdad `DataQualityRepository` exigiría decidir un diseño no trivial que ninguna fase anterior especificó: si un incidente de "Kalshi con retraso" debe abrirse por mercado o de forma global (los datos de Binance son únicos por símbolo, pero el diagnóstico se calcula una vez por mercado dentro de `decision_cycle`, con hasta cientos de mercados por ciclo), y cómo evitar una consulta adicional a la base de datos por mercado y por ciclo solo para comprobar `has_open_event` (sección 44: rendimiento). Añadir esa lógica sin ese diseño resuelto habría sido una funcionalidad nueva no solicitada, no una corrección de auditoría — se documenta aquí honestamente en vez de conectarlo de forma apresurada.
