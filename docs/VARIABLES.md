# Variables (fase 5)

Documenta `backend/app/features/`, que implementa las secciones 16-19 de la especificación y las orquesta en un único vector versionado (`FeatureVector`, sección 14.8) mediante `feature_vector_builder.build_feature_vector`.

## Principio de diseño: prevención de fuga temporal explícita

Toda función de variables recibe un `as_of` explícito y datos ya acotados a ese instante (los repositorios de la fase 4 filtran con `before=as_of`). Además, `ensure_no_future_data` (en `price_series.py`) es una segunda barrera: si una serie de precios contiene, por error, un punto posterior a `as_of`, lanza `TemporalLeakError` en vez de ignorarlo silenciosamente. Ninguna función de este módulo consulta datos por su cuenta — todas son puras sobre datos ya cargados, lo que las hace triviales de probar sin base de datos.

## Módulos y qué implementan

### `bitcoin_price_features.py` (sección 16.1, 16.2)

- Retornos simples sobre siete ventanas estándar (5s a 15m) y retorno logarítmico.
- Volatilidad realizada (desviación estándar de retornos logarítmicos dentro de una ventana).
- Media móvil y distancia del precio actual a ella.
- Posición dentro del rango reciente (mínimo/máximo).
- Pendiente reciente (regresión lineal simple precio vs. tiempo).
- Rango verdadero y amplitud porcentual de una vela (a partir de `Candle`).
- Relación de régimen de volatilidad (ventana corta / ventana larga).

### `orderbook_features.py` (sección 16.3, sobre datos de Binance)

- Diferencial en puntos básicos, profundidad por lado (con límite de niveles configurable), desequilibrio (imbalance).
- Microprecio (ponderado por la cantidad del lado contrario) y su distancia al precio medio.
- Concentración en el mejor nivel de un lado.
- División de liquidez cercana/lejana según una distancia en puntos básicos.

### `wall_pressure_baseline.py` (sección 17)

Baseline conceptual reconstruido de forma independiente (ver `docs/CONTEXTO_BOT_ANTERIOR.md`): en vez de una distancia absoluta fija, usa el z-score del tamaño de cada nivel respecto a los demás del mismo lado, ponderado por cercanía al precio medio, para producir una puntuación en [-1, 1]. Incluye una medida de persistencia de una pared a través de múltiples instantáneas sucesivas. Es un comparador, nunca el modelo campeón por defecto.

### `kalshi_features.py` (sección 18)

- Punto medio de SÍ y de NO, diferencial, profundidad de un solo nivel (limitación real: ver `docs/LIMITACIONES.md`, Kalshi no expone el libro completo sin autenticación).
- Brecha de consistencia entre SÍ y NO (`|mid(SÍ) + mid(NO) - 1|`).
- Distancia a los extremos de probabilidad (0 o 1).
- Tiempo restante hasta el cierre.
- Reutiliza las funciones genéricas de `bitcoin_price_features` (retorno, volatilidad) sobre una serie derivada del punto medio de SÍ — la estadística de una ventana de retornos es la misma sea cual sea el activo subyacente.

### `cross_features.py` (sección 19)

- Distancia (con signo) del precio actual de Bitcoin al umbral del mercado, normalizada por precio×volatilidad y dividida por la raíz del tiempo restante.
- **Probabilidad estadística base de superar el umbral** (`compute_base_exceedance_probability`): bajo un paseo aleatorio log-normal *sin deriva* (no asume que Bitcoin suba o baje, sección 4.3), calibrado con la volatilidad realmente observada, usando la función de distribución acumulada normal estándar (`statistics.NormalDist`, librería estándar de Python — sin dependencias nuevas). Es una referencia estadística (comparable a las de la sección 21.1), nunca la predicción de un modelo entrenado — eso llega en la fase 8.
- Desacuerdo entre esa probabilidad base y la probabilidad implícita del mercado de Kalshi.
- Velocidad de convergencia hacia el umbral (a partir de la pendiente reciente del precio).
- Liquidez relativa entre Kalshi y Binance (una relación de escala, no una proporción con unidades comparables).
- Cercanía al cierre (fracción del horizonte total que queda).

**No implementado deliberadamente**: "retraso aparente entre proveedores" y "sensibilidad del precio de Kalshi al subyacente" (sección 19) requerirían una regresión de correlación cruzada entre dos series temporales independientes con muestreo distinto; no se aproximó de forma poco confiable. Documentado en `docs/LIMITACIONES.md`.

## Orquestación: `feature_vector_builder.py`

`build_feature_vector(market_id, inputs) -> FeatureVector` es el único punto de entrada que el resto del sistema debería usar — nunca se deben llamar los módulos de variables por separado, para que `FEATURE_VECTOR_VERSION` (actualmente `"v1"`) siempre describa el conjunto completo y coherente de variables usado en una decisión.

- `FeatureVectorInputs` agrupa: el mercado interpretado (`NormalizedMarket`, fase 2), la serie de precios de Bitcoin ya acotada, el estado actual del libro de Binance y, opcionalmente, su historial reciente (para persistencia de paredes), la cotización actual de Kalshi y su historial reciente (para velocidad/volatilidad).
- Toda variable ausente por falta de datos se serializa como `null`, nunca se omite silenciosamente ni se sustituye por un valor inventado.
- El resultado se serializa a JSON (`Decimal` → cadena, para no perder precisión) y se calcula un hash SHA-256 del contenido — útil para auditar reproducibilidad entre ejecuciones.
- Persistido vía `FeatureVectorRepository` en la tabla `feature_vectors` (sección 14.8), con `market_id`, `timestamp_decision`, `feature_version`, `content_hash` y `label_available` (para cuando la fase 8 necesite marcar qué vectores ya tienen una etiqueta de resultado).

## Verificación

93 pruebas nuevas cubren cada función matemática con valores calculados a mano (no solo comprobaciones de que "no lanza una excepción"), más una prueba de integración de `build_feature_vector` que ejercita los siete módulos juntos con datos realistas. Además, se ejecutó el cálculo real contra datos efectivamente ingeridos en vivo desde producción (mercados reales de `KXBTC`, ticks y libro de órdenes reales de BTCUSDT) para confirmar que la orquestación funciona con datos reales, no solo sintéticos — ver `docs/PLAN_DE_IMPLEMENTACION.md`, registro de la fase 5. Esa misma verificación en vivo encontró un error real (`TypeError` al comparar un datetime naive contra uno "aware" — ver `app/models/types.py::UTCDateTime`) que ninguna prueba unitaria con datos sintéticos había detectado.
