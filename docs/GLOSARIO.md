# Glosario

Se amplía al final de cada fase, a medida que se introducen términos nuevos. Solo incluye términos que ya existen en el código.

## Estados operativos (sección 6)

| Término visible | Significado |
|---|---|
| **SUBE** | La evidencia disponible favorece un movimiento ascendente de Bitcoin y existe ventaja suficiente para operar. |
| **BAJA** | La evidencia disponible favorece un movimiento descendente de Bitcoin y existe ventaja suficiente para operar. |
| **NO OPERAR** | Los datos pueden ser válidos, pero no hay ventaja suficiente o el riesgo no lo justifica. |
| **FALTAN DATOS** | Información ausente, atrasada o inconsistente; no es seguro concluir nada. |
| **MERCADO NO COMPATIBLE** | Las reglas del mercado no pueden traducirse de forma fiable a una pregunta direccional sobre Bitcoin. |
| **VALIDACIÓN EN CURSO** | Todavía no hay suficiente evidencia histórica para aprobar el modelo o la configuración actual. |

## Interpretación de mercados (sección 7-8, ver `docs/INTERPRETACION_DE_MERCADOS.md`)

| Término interno | Significado |
|---|---|
| **Mercado compatible** | `MarketDirectionInterpreter` reconoció un patrón de dirección de precio de Bitcoin en las reglas del mercado. |
| **Lado favorecido** | Cuál de las dos posiciones de un mercado de Kalshi (SÍ / NO) se beneficia de una dirección esperada de Bitcoin. |
| **Dirección** | Si se espera que Bitcoin suba o baje, independientemente de qué lado de Kalshi eso favorezca. |
| **Confianza de interpretación** | Qué tan seguro está el intérprete de haber entendido correctamente las reglas de un mercado (0 a 1). |
| **Umbral estructurado** | Un nivel de precio (y comparador) que el proveedor entrega ya estructurado, en vez de tener que extraerlo del texto de las reglas. |

## Calidad y riesgo (definiciones completas cuando se implementen en fases 4/6)

| Término visible | Significado |
|---|---|
| **BUENA / ACEPTABLE / INSUFICIENTE** | Nivel de calidad de los datos disponibles para tomar una decisión. |
| **BAJO / MEDIO / ALTO** | Nivel de riesgo estimado de una señal. |

## Aviso

> Esta herramienta ofrece análisis probabilístico. No garantiza resultados y no ejecuta operaciones.
