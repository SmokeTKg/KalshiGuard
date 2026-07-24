/** Funciones puras compartidas por todo lo que necesita calcular la próxima
 * evaluación programada (encabezado y tarjeta de decisión): el backend
 * recalcula la señal solo en los minutos que expone `GET /system/status`
 * (`evaluacion_minutos`, 14/29/44/59 por defecto) — nunca se recalcula nada
 * aquí, solo se deriva cuánto falta según el reloj local. */

export function proximaEvaluacion(minutos: number[], ahora: Date): Date {
  const orden = [...minutos].sort((a, b) => a - b);
  const base = new Date(ahora);
  base.setSeconds(0, 0);
  for (const minuto of orden) {
    const objetivo = new Date(base);
    objetivo.setMinutes(minuto);
    if (objetivo.getTime() > ahora.getTime()) {
      return objetivo;
    }
  }
  // Todos los minutos programados de esta hora ya pasaron: el próximo es el
  // primero de la hora siguiente. `orden` nunca está vacío aquí (el llamador
  // lo garantiza), pero se usa 0 como respaldo defensivo.
  const siguienteHora = new Date(base);
  siguienteHora.setHours(base.getHours() + 1);
  siguienteHora.setMinutes(orden[0] ?? 0);
  return siguienteHora;
}

export function formatearRestante(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const minutos = Math.floor(total / 60);
  const segundos = total % 60;
  return `${String(minutos).padStart(2, "0")}:${String(segundos).padStart(2, "0")}`;
}

/** Antigüedad legible de un dato real (hace cuánto se recibió), para los
 * indicadores de conexión que dependen de la recepción reciente de datos y
 * no solo de que el proceso siga encendido. */
export function formatearAntiguedad(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  if (total < 5) {
    return "hace instantes";
  }
  if (total < 60) {
    return `hace ${total} s`;
  }
  const minutos = Math.floor(total / 60);
  if (minutos < 60) {
    return `hace ${minutos} min`;
  }
  const horas = Math.floor(minutos / 60);
  return `hace ${horas} h`;
}
