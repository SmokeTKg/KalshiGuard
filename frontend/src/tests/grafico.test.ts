/** La agrupación de la serie es la pieza que separa "precio en vivo" de
 * "línea legible": debe reducir ruido sin inventar, interpolar ni suavizar
 * ningún precio. */

import { describe, expect, it } from "vitest";

import { prepararSerie } from "../utils/grafico";

const AHORA_MS = new Date("2026-01-01T12:00:00Z").getTime();

function punto(segundosAtras: number, precio: number) {
  return { tiempo: new Date(AHORA_MS - segundosAtras * 1000).toISOString(), precio };
}

describe("prepararSerie", () => {
  it("descarta los puntos anteriores a la ventana móvil", () => {
    const serie = prepararSerie(
      [punto(20 * 60, 100), punto(16 * 60, 101), punto(60, 102), punto(3, 103)],
      AHORA_MS,
    );
    expect(serie.map((p) => p.valor)).toEqual([102, 103]);
  });

  it("agrupa varios ticks del mismo intervalo y conserva el último precio real", () => {
    // Tres ticks dentro del mismo segundo (y por tanto del mismo bloque de
    // 3 s): un único vértice, con el precio del tick más reciente — nunca un
    // promedio, que sería un precio que jamás existió.
    const serie = prepararSerie([punto(60.9, 100), punto(60.5, 105), punto(60.1, 110)], AHORA_MS);
    expect(serie).toHaveLength(1);
    expect(serie[0]?.valor).toBe(110);
  });

  it("ordena cronológicamente aunque los ticks lleguen desordenados", () => {
    const serie = prepararSerie([punto(10, 103), punto(300, 101), punto(60, 102)], AHORA_MS);
    expect(serie.map((p) => p.valor)).toEqual([101, 102, 103]);
  });

  it("produce instantes únicos y crecientes (lo que exige la librería de gráficas)", () => {
    const puntos = Array.from({ length: 60 }, (_v, i) => punto(120 - i, 100 + i));
    const serie = prepararSerie(puntos, AHORA_MS);
    const tiempos = serie.map((p) => p.tiempo);
    expect(new Set(tiempos).size).toBe(tiempos.length);
    expect([...tiempos].sort((a, b) => a - b)).toEqual(tiempos);
  });

  it("nunca supera el máximo de puntos y conserva el extremo más reciente", () => {
    const puntos = Array.from({ length: 900 }, (_v, i) => punto(900 - i, 100 + i));
    const serie = prepararSerie(puntos, AHORA_MS, 15 * 60, 3, 50);
    expect(serie).toHaveLength(50);
    // El último valor sigue siendo el precio real más reciente: la ventana
    // se recorta por la izquierda, nunca por la derecha.
    expect(serie[serie.length - 1]?.valor).toBe(999);
  });

  it("ignora timestamps y precios inválidos en vez de romper la gráfica", () => {
    const serie = prepararSerie(
      [{ tiempo: "no-es-fecha", precio: 999 }, punto(5, 100)],
      AHORA_MS,
    );
    expect(serie.map((p) => p.valor)).toEqual([100]);
  });

  it("sin datos dentro de la ventana devuelve una serie vacía, no un punto inventado", () => {
    expect(prepararSerie([punto(60 * 60, 100)], AHORA_MS)).toEqual([]);
  });
});
