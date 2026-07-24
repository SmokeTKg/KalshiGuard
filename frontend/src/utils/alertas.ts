/** Reglas puras del sistema de alertas (sección de notificaciones): ninguna
 * de estas funciones llama a la red, al DOM ni a ningún almacenamiento — solo
 * derivan un resultado a partir de datos que el backend ya entregó. Esto las
 * hace fáciles de probar y deja clara la separación entre "qué decide si algo
 * es una señal operable" (aquí) y "qué hacer con eso" (los hooks). */

import type { DecisionPresentacion } from "../types/presentacion";

/** Identificador estable de una evaluación concreta: combina el mercado y su
 * hora de cálculo (`actualizado_en`, el mismo campo que persiste el backend
 * como `timestamp_decision`). Dos respuestas de `/decisions/latest` con la
 * misma clave son, por construcción, la misma fila de `decision_records` —
 * nunca una evaluación nueva. */
export function claveEvaluacion(mercadoId: string, actualizadoEn: string): string {
  return `${mercadoId}::${actualizadoEn}`;
}

const CODIGOS_DIRECCIONALES = new Set(["SUBE", "BAJA"]);
const CALIDADES_ACEPTABLES = new Set(["BUENA", "ACEPTABLE"]);
const ESTADO_MERCADO_ABIERTO = "ABIERTO";

/** Una señal es "operable" solo si se cumplen TODAS las condiciones: nunca se
 * convierte un estado neutral (VALIDACIÓN EN CURSO, NO OPERAR, FALTAN DATOS,
 * MERCADO NO COMPATIBLE) en SUBE/BAJA, y nunca se ignora una calidad de datos
 * insuficiente. */
export function esSenalOperable(decision: DecisionPresentacion): boolean {
  if (!CODIGOS_DIRECCIONALES.has(decision.resultado.codigo)) {
    return false;
  }
  if (!CALIDADES_ACEPTABLES.has(decision.calidad_datos.nivel.toUpperCase())) {
    return false;
  }
  if (decision.mercado.estado.toUpperCase() !== ESTADO_MERCADO_ABIERTO) {
    return false;
  }
  return true;
}

/** Confirma que una evaluación corresponde de verdad a un ciclo programado
 * (minuto 14/29/44/59, expuestos por el backend en `evaluacion_minutos`) y no
 * a, por ejemplo, la evaluación de arranque que `/decisions/latest` calcula
 * una sola vez cuando todavía no existe ningún registro. Sin minutos
 * conocidos (el backend aún no respondió), no bloquea — es más honesto dejar
 * pasar la alerta que suprimirla por un dato que todavía no llegó. */
export function esMinutoDeEvaluacionEsperado(actualizadoEnIso: string, minutosEsperados: number[]): boolean {
  if (minutosEsperados.length === 0) {
    return true;
  }
  const minuto = new Date(actualizadoEnIso).getMinutes();
  return minutosEsperados.includes(minuto);
}
