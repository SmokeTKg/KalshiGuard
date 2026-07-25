import "@testing-library/jest-dom/vitest";

import { vi } from "vitest";

/** `lightweight-charts` dibuja sobre `<canvas>`, que jsdom no implementa. Se
 * sustituye por un doble mínimo con la misma superficie de API que usa
 * `GraficaPrecio`, para que las pruebas de página puedan renderizar el árbol
 * completo. El comportamiento real de la gráfica se verifica en el navegador;
 * lo que sí se prueba aquí sin depender de la librería es `prepararSerie`,
 * que es la lógica propia (agrupación, orden, ventana y límite de puntos). */
vi.mock("lightweight-charts", () => {
  const serie = {
    setData: vi.fn(),
    applyOptions: vi.fn(),
  };
  const grafica = {
    addSeries: vi.fn(() => serie),
    subscribeCrosshairMove: vi.fn(),
    timeScale: vi.fn(() => ({ fitContent: vi.fn() })),
    resize: vi.fn(),
    remove: vi.fn(),
  };
  return {
    createChart: vi.fn(() => grafica),
    AreaSeries: "AreaSeries",
    ColorType: { Solid: "solid" },
    CrosshairMode: { Magnet: 1 },
    LineStyle: { Solid: 0, Dashed: 2 },
  };
});

/** jsdom tampoco implementa `ResizeObserver`, que la librería real usa para
 * `autoSize`. Un doble vacío basta: nada en las pruebas depende de un
 * redimensionado. */
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
}
