# Contexto sobre el bot anterior

Este documento aclara la relación entre KalshiGuard y un experimento anterior, construido por el hermano del usuario, que sirve únicamente como referencia conceptual histórica.

## Qué no existe

No existe, ni se buscó, ningún archivo fuente heredado de ese experimento. En particular no existe un archivo `original-replit-bot.js`, no se le pidió al usuario que lo proporcionara, y KalshiGuard no contiene ningún archivo que aparente preservar o migrar ese código. Todo el código de este repositorio se escribió desde cero para este proyecto.

## Qué ideas generales se tomaron como inspiración

Según la descripción disponible, aquel experimento:

- Consumía datos públicos de Bitcoin.
- Observaba el libro de órdenes en busca de concentraciones grandes de compra o venta ("paredes").
- Emitía señales cuando una pared superaba una distancia o tamaño fijo predefinido.

La única idea que se conserva conceptualmente en KalshiGuard es la de observar concentraciones de liquidez en el libro de órdenes como una señal candidata. Esa idea se reconstruye de forma independiente como un **baseline determinista** (`WallPressureBaseline`, sección 17 de la especificación), nunca como una copia del código anterior, y siempre etiquetado explícitamente como un comparador, no como el modelo principal del sistema.

## Limitaciones de aquel enfoque

- Usaba reglas fijas y distancias absolutas en lugar de variables normalizadas por volatilidad o contexto de mercado.
- No tenía un objetivo predictivo formal (no definía qué evento exacto intentaba anticipar ni en qué horizonte).
- No medía calibración: no había forma de saber si una probabilidad implícita en sus señales correspondía a una frecuencia real de acierto.
- No relacionaba la señal generada con la resolución oficial de un mercado de Kalshi — operaba sobre el movimiento de Bitcoin en abstracto, sin traducir eso a un mercado de predicción concreto con reglas propias.
- No aprendía de resultados pasados: las reglas eran estáticas independientemente de si acertaban o fallaban.

## Por qué no se considera aprendizaje automático

Un sistema de reglas fijas sobre distancias absolutas, sin ajuste de parámetros a partir de datos etiquetados, sin función de pérdida, sin validación fuera de muestra y sin medición de calibración, no constituye aprendizaje automático bajo ningún estándar razonable. Es un sistema experto simple. KalshiGuard lo reconoce como tal y lo usa exclusivamente como punto de comparación (baseline), nunca como el modelo campeón por defecto.

## Cómo KalshiGuard reemplaza ese enfoque

| Aspecto | Enfoque anterior | KalshiGuard |
|---|---|---|
| Variables | Distancias absolutas fijas | Variables normalizadas por volatilidad, profundidad relativa, percentiles y z-scores dentro de ventanas (sección 16-17) |
| Objetivo | Ninguno formal | Objetivo explícito ligado a la resolución oficial de Kalshi, más un objetivo direccional auxiliar con definición precisa de ventana temporal (sección 20) |
| Validación | Ninguna | Validación temporal walk-forward, sin fuga de información futura (secciones 20.4 y 23) |
| Probabilidad | Implícita en reglas, no verificada | Calibrada explícitamente (sigmoide/isotónica), medida con Brier score y error de calibración (sección 21.3) |
| Relación con el mercado | No existía | Traducción explícita y auditable entre dirección de Bitcoin y lado SÍ/NO de Kalshi, basada en la semántica normalizada del mercado (sección 8) |
| Gestión de modelos | No existía | Registro campeón/retador con criterios de promoción y reversión inmediata (sección 24) |

## Nota de transparencia

No existía un archivo original disponible para este proyecto. Todo lo anterior se documenta con base en la descripción funcional proporcionada por el usuario, no a partir de una auditoría de código real, porque ese código no fue ni será proporcionado ni requerido.
