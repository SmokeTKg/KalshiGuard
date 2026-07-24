import { describe, expect, it } from "vitest";

import { prepararSeriePrecio } from "../utils/grafico";

const AHORA = new Date("2026-01-01T12:00:00Z").getTime();

function punto(minutosAtras: number, precio: number) {
  return { tiempo: new Date(AHORA - minutosAtras * 60_000).toISOString(), precio };
}

describe("prepararSeriePrecio", () => {
  it("descarta puntos fuera de la ventana reciente", () => {
    const puntos = [punto(30, 100), punto(20, 101), punto(5, 102), punto(1, 103)];
    const resultado = prepararSeriePrecio(puntos, AHORA, 15 * 60_000);
    expect(resultado.map((p) => p.precio)).toEqual([102, 103]);
  });

  it("ordena por instante real aunque lleguen desordenados", () => {
    const puntos = [punto(1, 103), punto(5, 102), punto(10, 101)];
    const resultado = prepararSeriePrecio(puntos, AHORA, 15 * 60_000);
    expect(resultado.map((p) => p.precio)).toEqual([101, 102, 103]);
  });

  it("descarta duplicados exactos del mismo instante, conservando el más reciente", () => {
    const compartido = punto(2, 100).tiempo;
    const puntos = [
      { tiempo: compartido, precio: 100 },
      { tiempo: compartido, precio: 105 },
    ];
    const resultado = prepararSeriePrecio(puntos, AHORA, 15 * 60_000);
    expect(resultado).toEqual([{ tiempo: compartido, precio: 105 }]);
  });

  it("descarta timestamps inválidos en vez de romper el gráfico", () => {
    const puntos = [{ tiempo: "no-es-una-fecha", precio: 999 }, punto(1, 100)];
    const resultado = prepararSeriePrecio(puntos, AHORA, 15 * 60_000);
    expect(resultado.map((p) => p.precio)).toEqual([100]);
  });

  it("reduce por muestreo uniforme cuando hay más puntos que el máximo, conservando extremos", () => {
    const puntos = Array.from({ length: 50 }, (_valor, indice) => punto(15 - indice * 0.2, indice));
    const resultado = prepararSeriePrecio(puntos, AHORA, 15 * 60_000, 10);
    expect(resultado.length).toBe(10);
    expect(resultado[0]).toEqual(puntos[0]);
    expect(resultado[resultado.length - 1]).toEqual(puntos[puntos.length - 1]);
  });

  it("sin puntos en la ventana, devuelve una serie vacía en vez de inventar datos", () => {
    const puntos = [punto(60, 100), punto(45, 101)];
    const resultado = prepararSeriePrecio(puntos, AHORA, 15 * 60_000);
    expect(resultado).toEqual([]);
  });
});
