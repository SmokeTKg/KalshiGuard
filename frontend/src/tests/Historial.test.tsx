import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Historial } from "../pages/Historial";
import type { DecisionHistorialItem } from "../types/historial";

const METRICAS = {
  tamano_muestra: 60,
  conteos: { acertadas: 18, incorrectas: 12, abstenciones: 30 },
  precision_senales_porcentaje: 60,
  tasa_abstencion_porcentaje: 50,
  cobertura_porcentaje: 50,
  calibracion: { tamano_muestra: 0, brier_score: null, perdida_logaritmica: null, error_calibracion: null },
};

function registro(indice: number, sobrescrituras: Partial<DecisionHistorialItem> = {}): DecisionHistorialItem {
  return {
    fecha: `2026-07-24T1${indice % 10}:14:00Z`,
    mercado: {
      id: `KXBTC-26JUL2417-T${70000 + indice}`,
      pregunta: "Bitcoin price range on Jul 24, 2026?",
    },
    codigo: indice % 2 === 0 ? "NO OPERAR" : "SUBE",
    probabilidad_estimada_porcentaje: 64,
    probabilidad_mercado_porcentaje: 55,
    resultado_oficial: null,
    estado: "PENDIENTE",
    modelo: "MOTOR_INICIAL_v1",
    motor_origen: "Motor inicial",
    operable: indice % 2 !== 0,
    ...sobrescrituras,
  };
}

function stubFetch(decisiones: DecisionHistorialItem[], metricas: unknown = METRICAS) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      const cuerpo = url.includes("/decisions/metrics") ? metricas : { decisiones };
      return { ok: true, json: async () => cuerpo } as Response;
    }),
  );
}

function renderizar() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Historial />
    </QueryClientProvider>,
  );
}

function filasVisibles(): HTMLElement[] {
  const tabla = screen.getByRole("table");
  return within(tabla).getAllByRole("row").slice(1); // sin la fila de encabezado
}

describe("Historial", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("pagina en lugar de renderizar todos los registros a la vez", async () => {
    stubFetch(Array.from({ length: 55 }, (_v, i) => registro(i)));
    renderizar();
    await screen.findByRole("table");

    expect(filasVisibles()).toHaveLength(20);
    expect(screen.getByText(/55 registros/)).toBeInTheDocument();
    expect(screen.getByText(/Página 1 de 3/)).toBeInTheDocument();
  });

  it("permite avanzar de página", async () => {
    stubFetch(Array.from({ length: 55 }, (_v, i) => registro(i)));
    renderizar();
    await screen.findByRole("table");

    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));

    expect(screen.getByText(/Página 2 de 3/)).toBeInTheDocument();
    expect(filasVisibles()).toHaveLength(20);
  });

  it("cambia el tamaño de página y vuelve a la primera", async () => {
    stubFetch(Array.from({ length: 55 }, (_v, i) => registro(i)));
    renderizar();
    await screen.findByRole("table");

    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    fireEvent.change(screen.getByLabelText(/Por página/i), { target: { value: "50" } });

    expect(screen.getByText(/Página 1 de 2/)).toBeInTheDocument();
    expect(filasVisibles()).toHaveLength(50);
  });

  it("filtra por decisión", async () => {
    stubFetch(Array.from({ length: 10 }, (_v, i) => registro(i)));
    renderizar();
    await screen.findByRole("table");

    fireEvent.change(screen.getByLabelText(/^Decisión$/i), { target: { value: "SUBE" } });

    expect(screen.getByText(/5 registros/)).toBeInTheDocument();
  });

  it("traduce el nombre del mercado y oculta el título en inglés y el identificador", async () => {
    stubFetch([registro(0)]);
    renderizar();
    await screen.findByRole("table");

    const tabla = screen.getByRole("table");
    expect(within(tabla).getByText("Bitcoin — resolución del 24 de julio de 2026")).toBeInTheDocument();
    expect(tabla.textContent).not.toContain("Bitcoin price range");
    expect(tabla.textContent).not.toContain("KXBTC-26JUL2417");
  });

  it("muestra el detalle técnico solo al seleccionar una fila", async () => {
    stubFetch([registro(0)]);
    renderizar();
    await screen.findByRole("table");

    fireEvent.click(filasVisibles()[0] as HTMLElement);

    const panel = await screen.findByRole("dialog");
    expect(within(panel).getByText("Bitcoin price range on Jul 24, 2026?")).toBeInTheDocument();
    expect(within(panel).getByText("KXBTC-26JUL2417-T70000")).toBeInTheDocument();
  });

  it("oculta la precisión cuando no hay suficientes señales resueltas", async () => {
    stubFetch([registro(0)], {
      ...METRICAS,
      conteos: { acertadas: 2, incorrectas: 1, abstenciones: 0 },
      precision_senales_porcentaje: 67,
    });
    renderizar();
    await screen.findByRole("table");

    expect(screen.getByText(/Sin datos suficientes para calcular la precisión/i)).toBeInTheDocument();
    expect(screen.queryByText("67 %")).not.toBeInTheDocument();
  });
});
