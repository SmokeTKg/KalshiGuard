/** Presentación de una decisión: qué color e icono le corresponden, y cómo
 * mostrar el nombre de un mercado en español. Son funciones puras sobre los
 * códigos que el backend ya entrega traducidos — aquí nunca se decide nada,
 * solo se elige cómo mostrarlo. */

export type Tono = "success" | "danger" | "warning" | "info" | "neutral";

/** Colores por decisión (uno por cada estado posible del backend). */
const TONO_POR_DECISION: Record<string, Tono> = {
  SUBE: "success",
  BAJA: "danger",
  "NO OPERAR": "warning",
  "FALTAN DATOS": "warning",
  "VALIDACIÓN EN CURSO": "info",
  "MERCADO NO COMPATIBLE": "neutral",
};

export function tonoDecision(codigo: string): Tono {
  return TONO_POR_DECISION[codigo] ?? "neutral";
}

/** Niveles cualitativos (calidad de datos y riesgo). Riesgo se invierte
 * respecto a calidad: riesgo BAJO es bueno, calidad BAJA no existe. */
const TONO_POR_NIVEL: Record<string, Tono> = {
  BUENA: "success",
  ACEPTABLE: "warning",
  INSUFICIENTE: "danger",
  BAJO: "success",
  MEDIO: "warning",
  ALTO: "danger",
};

export function tonoNivel(nivel: string): Tono {
  return TONO_POR_NIVEL[nivel.toUpperCase()] ?? "neutral";
}

/** Una decisión es "operable" para efectos de presentación cuando el motor
 * emitió una dirección. La regla completa (calidad, mercado abierto) vive en
 * `utils/alertas.ts` y no se duplica aquí. */
export function esDireccional(codigo: string): boolean {
  return codigo === "SUBE" || codigo === "BAJA";
}

const MESES_EN_A_ES: Record<string, string> = {
  jan: "enero",
  feb: "febrero",
  mar: "marzo",
  apr: "abril",
  may: "mayo",
  jun: "junio",
  jul: "julio",
  aug: "agosto",
  sep: "septiembre",
  oct: "octubre",
  nov: "noviembre",
  dec: "diciembre",
};

/** Convierte el título interno de Kalshi ("Bitcoin price range on Jul 24,
 * 2026?") en un nombre legible en español ("Bitcoin — resolución del 24 de
 * julio de 2026"). El título original y el identificador se conservan sin
 * tocar: solo se usan en el panel de detalles, nunca como texto principal.
 *
 * Si el título no encaja con el patrón conocido, se devuelve un nombre
 * genérico en español en vez de dejar texto en inglés a la vista. */
export function nombreMercadoLegible(titulo: string): string {
  const coincidencia = /([A-Za-z]{3})[a-z]*\s+(\d{1,2}),?\s+(\d{4})/.exec(titulo);
  if (!coincidencia) {
    return "Bitcoin — mercado de resolución";
  }
  const [, mesEn, dia, anio] = coincidencia;
  const mes = MESES_EN_A_ES[(mesEn ?? "").toLowerCase()];
  if (!mes) {
    return "Bitcoin — mercado de resolución";
  }
  return `Bitcoin — resolución del ${Number(dia)} de ${mes} de ${anio}`;
}
