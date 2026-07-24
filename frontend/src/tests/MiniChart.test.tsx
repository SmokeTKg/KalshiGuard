import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { MiniChart } from "../components/MiniChart";
import type { PuntoPrecio } from "../types/bitcoin";

const PUNTOS: PuntoPrecio[] = [
  { tiempo: "2026-01-01T00:00:00Z", precio: 100 },
  { tiempo: "2026-01-01T00:01:00Z", precio: 101 },
  { tiempo: "2026-01-01T00:02:00Z", precio: 99 },
];

type CallbackObservador = (entradas: Array<{ contentRect: { width: number; height: number } }>) => void;

/** jsdom no implementa `ResizeObserver`: se sustituye por un doble mínimo
 * que expone su callback para poder disparar manualmente un cambio de
 * tamaño, igual que haría el navegador real al redimensionar el contenedor. */
function instalarResizeObserverFalso() {
  let callbackGuardado: CallbackObservador | null = null;
  class ResizeObserverFalso {
    constructor(callback: CallbackObservador) {
      callbackGuardado = callback;
    }
    observe() {}
    disconnect() {}
  }
  vi.stubGlobal("ResizeObserver", ResizeObserverFalso);
  return {
    disparar: (width: number, height: number) => {
      callbackGuardado?.([{ contentRect: { width, height } }]);
    },
  };
}

describe("MiniChart", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("usa un tamaño inicial razonable antes de medir el contenedor real", () => {
    instalarResizeObserverFalso();
    const { container } = render(<MiniChart puntos={PUNTOS} />);

    const svg = container.querySelector("svg");
    expect(svg).not.toBeNull();
    expect(svg?.getAttribute("viewBox")).toBe("0 0 640 280");
  });

  it("ajusta el viewBox al tamaño real del contenedor cuando ResizeObserver lo reporta", () => {
    const observador = instalarResizeObserverFalso();
    const { container } = render(<MiniChart puntos={PUNTOS} />);

    act(() => {
      observador.disparar(920, 300);
    });

    const svg = container.querySelector("svg");
    // El viewBox pasa a coincidir con los píxeles CSS reales del
    // contenedor: con preserveAspectRatio="none", esto es lo que evita que
    // el trazo se deforme (escalado no uniforme en X e Y).
    expect(svg?.getAttribute("viewBox")).toBe("0 0 920 300");
  });

  it("ignora una medición inválida (ancho o alto en cero)", () => {
    const observador = instalarResizeObserverFalso();
    const { container } = render(<MiniChart puntos={PUNTOS} />);

    act(() => {
      observador.disparar(0, 0);
    });

    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("viewBox")).toBe("0 0 640 280");
  });

  it("sin ResizeObserver disponible, se queda con el tamaño inicial en vez de fallar", () => {
    vi.stubGlobal("ResizeObserver", undefined);
    const { container } = render(<MiniChart puntos={PUNTOS} />);

    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("viewBox")).toBe("0 0 640 280");
  });
});
