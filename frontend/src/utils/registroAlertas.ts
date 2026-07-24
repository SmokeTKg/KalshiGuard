/** Persistencia local (siempre `localStorage`, nunca el backend) para el
 * sistema de alertas:
 *
 * 1. Qué fue la última evaluación ya vista por este navegador — evita
 *    repetir la misma alerta al recargar la página, cambiar de sección o
 *    volver a recibir la misma respuesta de `/decisions/latest`.
 * 2. Un registro acotado de evaluaciones vistas, con su calidad de datos y si
 *    fueron operables/notificadas — la página de Historial lo usa para
 *    mostrar esas tres columnas. El backend no expone calidad de datos en
 *    `/decisions/history` hoy, así que esto solo puede completarse para
 *    evaluaciones que este navegador presenció en vivo; las filas más
 *    antiguas (o vistas desde otro dispositivo) muestran honestamente "No
 *    aplica" en vez de un valor inventado.
 *
 * Todas las funciones son seguras de llamar aunque `localStorage` no exista
 * o esté lleno (modo privado, cuota excedida): fallan en silencio, nunca
 * rompen la alerta visual que sí depende de React, no de este módulo. */

const CLAVE_ULTIMA_VISTA = "kalshiguard.alertas.ultima_evaluacion_vista";
const CLAVE_REGISTRO = "kalshiguard.alertas.registro";
const MAX_REGISTROS = 300;

export interface RegistroEvaluacion {
  clave: string;
  fecha: string;
  calidadDatos: string;
  operable: boolean;
  notificado: boolean;
}

function almacen(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function obtenerUltimaClaveVista(): string | null {
  try {
    return almacen()?.getItem(CLAVE_ULTIMA_VISTA) ?? null;
  } catch {
    return null;
  }
}

export function guardarUltimaClaveVista(clave: string): void {
  try {
    almacen()?.setItem(CLAVE_ULTIMA_VISTA, clave);
  } catch {
    // Se ignora: en el peor caso, una alerta podría repetirse tras recargar.
  }
}

function leerRegistroCompleto(): RegistroEvaluacion[] {
  try {
    const crudo = almacen()?.getItem(CLAVE_REGISTRO);
    if (!crudo) {
      return [];
    }
    const datos: unknown = JSON.parse(crudo);
    return Array.isArray(datos) ? (datos as RegistroEvaluacion[]) : [];
  } catch {
    return [];
  }
}

export function registrarEvaluacion(registro: RegistroEvaluacion): void {
  try {
    const lista = leerRegistroCompleto();
    lista.push(registro);
    almacen()?.setItem(CLAVE_REGISTRO, JSON.stringify(lista.slice(-MAX_REGISTROS)));
  } catch {
    // Se ignora: la fila simplemente no quedará disponible para el Historial.
  }
}

export function obtenerRegistroPorClave(clave: string): RegistroEvaluacion | null {
  return leerRegistroCompleto().find((item) => item.clave === clave) ?? null;
}
