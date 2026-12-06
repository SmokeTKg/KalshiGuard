# Interpretación de mercados

Documenta `MarketDirectionInterpreter` (`backend/app/domain/market_direction_interpreter.py`), el componente central de la sección 7 de la especificación. Su trabajo es convertir los metadatos crudos de un mercado (`RawMarketInput`) en una representación semántica normalizada (`NormalizedMarket`) que el resto del sistema pueda usar sin volver a leer texto libre.

## Qué recibe

`RawMarketInput`: título, subtítulo, texto de reglas, fuente de resolución, apertura/cierre/resolución, activo, símbolo, zona horaria y, opcionalmente, un umbral y comparador ya estructurados si el proveedor los entrega directamente (por ejemplo, `floor_strike`/`cap_strike` de Kalshi — esto se conectará en la fase 3).

## Qué produce

`NormalizedMarket`, con los campos de la sección 7: activo, tipo de evento, comparador, umbral(es), ventana temporal, fuente de resolución, dirección favorable para SÍ/NO, horizonte en segundos, compatibilidad, motivo de incompatibilidad y confianza de interpretación.

## Orden de prioridad al interpretar

1. **Datos estructurados**: si `structured_comparator` y `structured_threshold` vienen provistos, se usan directamente con confianza `1.0`, ignorando el texto. Esto es lo que ocurrirá en producción una vez que la fase 3 conecte el cliente real de Kalshi, que expone umbrales estructurados para la mayoría de sus mercados.
2. **Heurísticas de texto** sobre título + subtítulo + reglas, solo cuando no hay datos estructurados.

## Qué NO es este componente

No es un modelo de lenguaje. No "entiende" las reglas: reconoce un conjunto fijo de patrones textuales en inglés (idioma real de las reglas de Kalshi) mediante expresiones regulares deterministas. Esto es intencional (sección 7: "nunca determines la dirección basándote únicamente en palabras sueltas del título") — el sistema exige un patrón completo (verbo direccional + número) y, ante cualquier ambigüedad, prefiere declarar el mercado no compatible en vez de adivinar.

## Tipos de evento reconocidos

| Patrón textual (ejemplos) | `EventType` | Traducible a lado (sección 8) |
|---|---|---|
| "above/greater than/exceeds $X" | `PRICE_ABOVE_THRESHOLD_AT_CLOSE` | Sí — SUBE→SÍ, BAJA→NO |
| "below/less than/under $X" | `PRICE_BELOW_THRESHOLD_AT_CLOSE` | Sí — SUBE→NO, BAJA→SÍ |
| "between $X and $Y" | `PRICE_WITHIN_RANGE` | No — una dirección aislada no basta |
| "reach/touch/hit $X" | `TOUCH_LEVEL_BEFORE_DATE` | No — depende de la trayectoria |
| "never reach / fails to reach / stays below $X" | `FAIL_TO_TOUCH_LEVEL` | No — depende de la trayectoria |
| "daily/intraday/today's close" + umbral | `DAILY_OR_INTRADAY_CLOSE` | Sí, igual que above/below |
| "rise/increase by X%" o "fall/decrease by X%" | `PERCENTAGE_CHANGE` | Sí — según el signo del comparador |
| menciona volumen, tasa de hash, interés abierto, etc. | `NON_DIRECTIONAL` | No aplica — mercado no compatible |
| nada de lo anterior coincide | `UNKNOWN_FORMAT` | No aplica — mercado no compatible |

`DAILY_OR_INTRADAY_CLOSE` es una interpretación propia de KalshiGuard, no una categoría textual de Kalshi: se asigna cuando el texto combina un umbral above/below con una mención explícita de cierre diario/intradía, para distinguir esos mercados de una comparación genérica "at close". Funcionalmente se traduce igual que `PRICE_ABOVE/BELOW_THRESHOLD_AT_CLOSE`.

## Reglas de seguridad del parser

- **Activo primero**: si el texto no menciona "bitcoin", "btc", "btcusdt" o "xbt", el mercado se marca incompatible inmediatamente, sin intentar ninguna otra interpretación.
- **Métricas no direccionales**: si el texto menciona volumen de operaciones, tasa de hash, interés abierto u otras métricas que no son el precio, se clasifica como `NON_DIRECTIONAL` aunque contenga números y palabras como "above" — evita falsos positivos sobre mercados que no preguntan por el precio.
- **Restatement consistente vs. contradicción real**: las reglas de Kalshi suelen repetir la misma condición en ambos sentidos ("resolves YES if above $100,000; resolves NO if below $100,000"). El parser solo declara ambigüedad si encuentra un umbral *distinto* para "above" y otro para "below" en el mismo texto; si es el mismo número, lo trata como una repetición válida.
- **Umbral cero como señal de error, no de dato**: cualquier expresión regular que capturara accidentalmente un umbral vacío o inválido se descarta (`_to_decimal` devuelve `None` ante una conversión inválida), nunca se sustituye por `0` de forma silenciosa.

## Traducción dirección → lado (sección 8)

Implementada en `direction_translation.py`, es una función pura de `(dirección, NormalizedMarket) → lado favorecido | None`. Nunca infiere el lado para tipos de evento donde la relación depende de la trayectoria del precio (toque de nivel, fallo de toque, rango): en esos casos `favored_side` es `None` explícitamente, y el motor de decisión (fase 6) deberá tratarlo como información insuficiente para operar — no como "sin señal por ahora", sino como una limitación estructural de esos mercados con las variables actuales.

## Limitaciones conocidas

- El parser es un conjunto de heurísticas en inglés; no cubre variaciones idiomáticas no anticipadas en las reglas reales de Kalshi. Cuando la fase 3 conecte datos reales, se ampliará la batería de pruebas con formulaciones reales observadas y, si el volumen de "no reconocidos" es alto, se revisará el enfoque (posiblemente incorporando los umbrales estructurados de Kalshi como fuente principal en vez de respaldo).
- No resuelve mercados de "toque de nivel" o de rango a un lado concreto — esto requiere variables adicionales (distancia, tiempo, volatilidad) que se construyen en la fase 5.
- La detección de activo es por coincidencia de subcadena, no por símbolo validado contra una lista oficial; un mercado que mencione "bitcoin" de forma incidental sin ser realmente sobre su precio podría pasar el primer filtro pero luego ser descartado por el filtro de métricas no direccionales o por no encontrar un patrón de precio reconocible.
