# Recuperación

Documenta el comportamiento real de recuperación implementado hasta la fase 4. Se amplía en fases posteriores (especialmente la 9, deriva y operación).

## Qué hacer si Kalshi se desconecta

No hace falta ninguna acción manual: `KalshiSnapshotService`/`MarketDiscoveryService` simplemente fallan en su próximo ciclo de sondeo (`IngestionJobs._run_job` captura la excepción, registra un `AuditEvent` con `result="error"` y no bloquea el resto de la aplicación). En el siguiente ciclo (`MARKET_REFRESH_SECONDS`) se reintenta automáticamente. Mientras tanto, `DataQualityService` detecta que `kalshi_timestamp` supera `STALE_KALSHI_SECONDS` y marca la calidad como `INSUFICIENTE`, lo que bloqueará cualquier señal (fase 6).

## Qué hacer si Binance pierde secuencia

`LocalOrderBook` detecta el hueco de forma determinista (`OrderBookSyncState.GAP_DETECTED`) y deja de aplicar actualizaciones para no operar sobre un libro inconsistente (sección 10: "No continúes con un libro inconsistente"). `BinanceIngestionService.refresh_orderbook_snapshot()` es la operación de recuperación: pide una instantánea REST nueva, llama a `LocalOrderBook.reset_for_resync()` y reconstruye el libro desde cero. Esto ya ocurre automáticamente cada `BINANCE_ORDERBOOK_REFRESH_SECONDS` como tarea periódica, así que un hueco se autocorrige en, como máximo, ese intervalo. `DataQualityService` marca `SEQUENCE_GAP` (severidad que bloquea señales) mientras el estado no sea `SYNCHRONIZED`.

## Qué hacer si la base de datos falla

No implementado todavía como caso especial: si una tarea de ingesta no puede escribir, `IngestionJobs._run_job` captura la excepción y registra el fallo (en una sesión nueva, ya que la sesión original pudo quedar en un estado inválido). La aplicación web seguirá respondiendo con los últimos datos ya persistidos. Una estrategia de reintento con backoff específico para fallos de base de datos, y alertas activas, quedan pendientes para la fase 9.

## Qué hacer si un modelo no carga / cómo volver al modelo anterior / cómo reconstruir métricas

No aplica todavía — no existe ningún modelo (fase 8).

## Cómo recuperar desde respaldo

No aplica todavía — las políticas de respaldo se documentarán en `docs/DESPLIEGUE.md` cuando exista un entorno Docker verificado.

## Cómo iniciar en modo de recolección

El sistema siempre inicia en modo de recolección: `ENABLE_BACKGROUND_JOBS=true` (por defecto) activa las cuatro tareas periódicas de ingesta (descubrimiento de mercados, cotizaciones de Kalshi, ticks de Binance, libro de Binance) sin necesitar ningún modelo entrenado ni mercados resueltos. Puede desactivarse por completo con `ENABLE_BACKGROUND_JOBS=false` (sección 43: "poder desactivarse por configuración").

## Verificado en este entorno

Se ejecutó el backend real (`uvicorn`) con el planificador activo contra producción real durante varios minutos: los ticks de Binance, las instantáneas del libro de órdenes y las velas se persistieron correctamente, y `AuditEvent` registró cada ejecución exitosa. Ver `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 4.
