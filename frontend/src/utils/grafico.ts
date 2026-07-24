/** Prepara la serie combinada (velas del backend + stream en vivo de Binance)
 * para el gráfico de precio: la recorta a una ventana reciente real (por
 * defecto, los últimos 15 minutos pedidos), la ordena por instante real y
 * descarta duplicados exactos — nunca inventa ni interpola puntos. Sin esto,
 * mezclar velas de 1 minuto con ticks de Binance (mucho más frecuentes) y
 * graficarlos por índice en vez de por tiempo real distorsiona la forma de
 * la línea. */

import type { PuntoPrecio } from "../types/bitcoin";

const VENTANA_MS_POR_DEFECTO = 15 * 60 * 1000;
const MAX_PUNTOS_POR_DEFECTO = 300;

export function prepararSeriePrecio(
  puntos: PuntoPrecio[],
  ahora: number,
  ventanaMs: number = VENTANA_MS_POR_DEFECTO,
  maxPuntos: number = MAX_PUNTOS_POR_DEFECTO,
): PuntoPrecio[] {
  const limite = ahora - ventanaMs;

  const ordenados = puntos
    .map((punto) => ({ punto, instante: new Date(punto.tiempo).getTime() }))
    .filter(({ instante }) => Number.isFinite(instante) && instante >= limite)
    .sort((a, b) => a.instante - b.instante);

  const sinDuplicados: { punto: PuntoPrecio; instante: number }[] = [];
  for (const actual of ordenados) {
    const anterior = sinDuplicados[sinDuplicados.length - 1];
    if (anterior && anterior.instante === actual.instante) {
      sinDuplicados[sinDuplicados.length - 1] = actual;
    } else {
      sinDuplicados.push(actual);
    }
  }

  if (sinDuplicados.length <= maxPuntos || maxPuntos < 2) {
    return sinDuplicados.map((item) => item.punto);
  }

  const paso = (sinDuplicados.length - 1) / (maxPuntos - 1);
  const muestreados: PuntoPrecio[] = [];
  for (let i = 0; i < maxPuntos; i += 1) {
    const indice = Math.round(i * paso);
    const item = sinDuplicados[indice];
    if (item) {
      muestreados.push(item.punto);
    }
  }
  return muestreados;
}
