/** Formateadores compartidos por toda la interfaz. Ninguno calcula nada: solo
 * dan formato a valores que el backend ya entregó. Cuando un dato no existe
 * devuelven siempre el mismo texto ("No disponible") en vez de un 0, un guion
 * o un valor inventado. */

import { TEXTOS } from "../content/textos";

const LOCALE = "es";

export function formatearPrecio(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  return valor.toLocaleString(LOCALE, {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });
}

/** Precios de contrato de Kalshi: siempre entre 0 y 1, así que necesitan dos
 * decimales para ser legibles (0,57 US$), a diferencia del precio de Bitcoin. */
export function formatearPrecioContrato(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  return valor.toLocaleString(LOCALE, {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function formatearPorcentaje(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  return `${valor} %`;
}

export function formatearVariacion(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  const signo = valor > 0 ? "+" : "";
  return `${signo}${valor.toLocaleString(LOCALE, { maximumFractionDigits: 2 })} %`;
}

export function formatearNumero(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  return valor.toLocaleString(LOCALE, { maximumFractionDigits: 0 });
}

export function formatearHora(valor: string | number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) {
    return TEXTOS.noDisponible;
  }
  return fecha.toLocaleTimeString(LOCALE, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatearFechaHora(valor: string | number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) {
    return TEXTOS.noDisponible;
  }
  return fecha.toLocaleString(LOCALE, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Antigüedad de un dato ("hace 2 s"), para que la frescura se vea de un
 * vistazo junto a la hora exacta. Devuelve `null` cuando no hay una marca de
 * tiempo real de la que derivarla — el llamador simplemente no muestra nada,
 * en vez de inventar una edad. */
export function formatearEdad(milisegundos: number | null | undefined): string | null {
  if (milisegundos === null || milisegundos === undefined) {
    return null;
  }
  const segundos = Math.max(0, Math.floor(milisegundos / 1000));
  if (segundos < 60) {
    return `hace ${segundos} s`;
  }
  const minutos = Math.floor(segundos / 60);
  if (minutos < 60) {
    return `hace ${minutos} min`;
  }
  return `hace ${Math.floor(minutos / 60)} h`;
}

/** Duración legible a partir de segundos restantes. `null`/0/negativo se
 * consideran "no disponible": un contador en cero no aporta información. */
export function formatearDuracion(segundos: number | null | undefined): string {
  if (segundos === null || segundos === undefined || segundos <= 0) {
    return TEXTOS.noDisponible;
  }
  const horas = Math.floor(segundos / 3600);
  const minutos = Math.floor((segundos % 3600) / 60);
  if (horas > 0) {
    return `${horas} h ${minutos} min`;
  }
  if (minutos > 0) {
    return `${minutos} min`;
  }
  return `${segundos} s`;
}
