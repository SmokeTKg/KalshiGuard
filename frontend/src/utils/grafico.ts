/** Prepara la serie que se dibuja en la gráfica de precio.
 *
 * El precio principal de la interfaz se actualiza con CADA tick real. La
 * gráfica, en cambio, no dibuja un vértice por tick: eso produce ruido visual
 * y una línea desordenada. Aquí los ticks reales se agrupan en intervalos
 * cortos y de cada intervalo se conserva el ÚLTIMO precio realmente recibido.
 *
 * La agrupación solo reduce ruido — nunca cambia el significado de los datos:
 *
 * - No se interpola ningún punto.
 * - No se inventa movimiento.
 * - No se suavizan ni promedian precios (un promedio sería un precio que
 *   nunca existió; el último del intervalo sí ocurrió de verdad).
 * - El instante de cada punto es el del intervalo real al que pertenece.
 * - El último punto de la serie es el último precio real recibido, así que
 *   coincide siempre con el precio grande que muestra la interfaz.
 */

import type { PuntoPrecio } from "../types/bitcoin";

/** Segundos por intervalo de agrupación. Dentro del rango 2-5 s pedido:
 * suficiente para eliminar el ruido de varios ticks por segundo sin perder
 * ningún movimiento real perceptible en una ventana de 15 minutos. */
export const INTERVALO_SEGUNDOS = 3;

export const VENTANA_SEGUNDOS = 15 * 60;

/** Tope de vértices dibujados. Con intervalos de 3 s, 15 minutos caben en
 * 300 puntos; el margen extra evita recortar la ventana por redondeos. */
export const MAX_PUNTOS = 320;

/** Punto listo para la librería de gráficas: tiempo en segundos UTC. */
export interface PuntoSerie {
  tiempo: number;
  valor: number;
}

export function prepararSerie(
  puntos: PuntoPrecio[],
  ahoraMs: number,
  ventanaSegundos: number = VENTANA_SEGUNDOS,
  intervaloSegundos: number = INTERVALO_SEGUNDOS,
  maxPuntos: number = MAX_PUNTOS,
): PuntoSerie[] {
  const limiteSegundos = Math.floor(ahoraMs / 1000) - ventanaSegundos;

  // Último precio real observado dentro de cada intervalo. Se recorre
  // guardando también el instante exacto para saber cuál es "el último"
  // cuando llegan varios ticks al mismo intervalo en cualquier orden.
  const porIntervalo = new Map<number, { instante: number; precio: number }>();

  for (const punto of puntos) {
    const instante = new Date(punto.tiempo).getTime();
    if (!Number.isFinite(instante) || !Number.isFinite(punto.precio)) {
      continue;
    }
    const segundos = Math.floor(instante / 1000);
    if (segundos < limiteSegundos) {
      continue;
    }
    const intervalo = Math.floor(segundos / intervaloSegundos) * intervaloSegundos;
    const previo = porIntervalo.get(intervalo);
    if (previo === undefined || instante >= previo.instante) {
      porIntervalo.set(intervalo, { instante, precio: punto.precio });
    }
  }

  const serie = [...porIntervalo.entries()]
    .map(([tiempo, { precio }]) => ({ tiempo, valor: precio }))
    .sort((a, b) => a.tiempo - b.tiempo);

  // Si sobran puntos se descartan los MÁS ANTIGUOS: la ventana móvil siempre
  // termina en el presente, nunca se recorta el extremo derecho.
  return serie.length > maxPuntos ? serie.slice(serie.length - maxPuntos) : serie;
}
