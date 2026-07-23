import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TEXTOS } from "../content/textos";
import { PaginaHistorial } from "../pages/PaginaHistorial";
import type { Historial, MetricasEvaluacion } from "../types/historial";

const HISTORIAL_VACIO: Historial = { decisiones: [] };

const HISTORIAL_CON_DATOS: Historial = {
  decisiones: [
    {
      fecha: "2026-01-01T00:00:00Z",
      mercado: { id: "KXBTC-TEST", pregunta: "¿Bitcoin estará por encima de $100,000?" },
      codigo: "SUBE",
      probabilidad_estimada_porcentaje: 64,
      probabilidad_mercado_porcentaje: 55,
      resultado_oficial: "YES",
      estado: "ACERTADA",
      modelo: "Sin modelo entrenado (validación en curso)",
    },
  ],
};

const METRICAS_SIN_DATOS: MetricasEvaluacion = {
  tamano_muestra: 0,
  conteos: { acertadas: 0, incorrectas: 0, abstenciones: 0 },
  precision_senales_porcentaje: null,
  tasa_abstencion_porcentaje: null,
  cobertura_porcentaje: null,
  calibracion: { tamano_muestra: 0, brier_score: null, perdida_logaritmica: null, error_calibracion: null },
};

const METRICAS_CON_DATOS: MetricasEvaluacion = {
  tamano_muestra: 4,
  conteos: { acertadas: 2, incorrectas: 1, abstenciones: 1 },
  precision_senales_porcentaje: 67,
  tasa_abstencion_porcentaje: 25,
  cobertura_porcentaje: 75,
  calibracion: { tamano_muestra: 0, brier_score: null, perdida_logaritmica: null, error_calibracion: null },
};

function stubFetch(historial: Historial, metricas: MetricasEvaluacion) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/decisions/history")) {
        return { ok: true, json: async () => historial } as Response;
      }
      if (url.includes("/decisions/metrics")) {
        return { ok: true, json: async () => metricas } as Response;
      }
      throw new Error(`URL inesperada en la prueba: ${url}`);
    }),
  );
}

function renderConCliente() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <PaginaHistorial />
    </QueryClientProvider>,
  );
}

describe("PaginaHistorial", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("muestra el mensaje de historial vacío cuando no hay decisiones", async () => {
    stubFetch(HISTORIAL_VACIO, METRICAS_SIN_DATOS);
    renderConCliente();
    await screen.findByText(TEXTOS.sinRegistrosHistorial);
  });

  it("muestra el aviso de datos insuficientes cuando la muestra es 0", async () => {
    stubFetch(HISTORIAL_VACIO, METRICAS_SIN_DATOS);
    renderConCliente();
    await screen.findByText(TEXTOS.sinDatosSuficientes);
    expect(screen.getByText(`${TEXTOS.tamanoMuestraEtiqueta}: 0`)).toBeInTheDocument();
  });

  it("muestra la tabla de historial con los datos reales", async () => {
    stubFetch(HISTORIAL_CON_DATOS, METRICAS_CON_DATOS);
    renderConCliente();

    await screen.findByText("SUBE");
    expect(screen.getByText("¿Bitcoin estará por encima de $100,000?")).toBeInTheDocument();
    expect(screen.getByText("ACERTADA")).toBeInTheDocument();
    expect(screen.getByText("64 %")).toBeInTheDocument();
    expect(screen.getByText("55 %")).toBeInTheDocument();
  });

  it("muestra las métricas de evaluación junto con el tamaño de muestra", async () => {
    stubFetch(HISTORIAL_CON_DATOS, METRICAS_CON_DATOS);
    renderConCliente();

    await screen.findByText(`${TEXTOS.tamanoMuestraEtiqueta}: 4`);
    expect(screen.getByText(`${TEXTOS.precisionSenalesEtiqueta}: 67 %`)).toBeInTheDocument();
    expect(screen.getByText(`${TEXTOS.tasaAbstencionEtiqueta}: 25 %`)).toBeInTheDocument();
  });

  it("no contiene texto en inglés no autorizado", async () => {
    stubFetch(HISTORIAL_CON_DATOS, METRICAS_CON_DATOS);
    const { container } = renderConCliente();
    await screen.findByText("SUBE");

    const textoVisible = container.textContent ?? "";
    const terminosProhibidos = ["Loading", "Error", "PENDING", "HIT", "MISS", "Filter"];
    for (const termino of terminosProhibidos) {
      expect(textoVisible).not.toContain(termino);
    }
  });
});
