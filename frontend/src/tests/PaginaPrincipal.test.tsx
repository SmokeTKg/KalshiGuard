import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TEXTOS } from "../content/textos";
import { PaginaPrincipal } from "../pages/PaginaPrincipal";
import type { DecisionPresentacion } from "../types/presentacion";

const ESTADO_SISTEMA = {
  kalshi_conectado: false,
  binance_conectado: false,
  datos_actualizados: false,
  modelo: "VALIDACIÓN EN CURSO",
  deriva: "SIN CAMBIOS RELEVANTES",
  ultima_actualizacion: null,
};

const SIN_MERCADOS = {
  mercados: [],
  mensaje: TEXTOS.sinMercadosCompatibles,
  explicacion: TEXTOS.explicacionSinMercados,
};

function decisionCompleta(): DecisionPresentacion {
  return {
    mercado: {
      id: "KXBTC-TEST",
      pregunta: "¿Bitcoin estará por encima de $100,000?",
      estado: "ABIERTO",
      cierre: "2026-01-01T12:00:00Z",
      tiempo_restante_segundos: 3600,
    },
    resultado: {
      codigo: "SUBE",
      titulo: "Se espera una subida",
      lado_favorecido: "SÍ",
      resumen: "Los datos favorecen una subida de Bitcoin.",
    },
    probabilidad: {
      estimada_porcentaje: 64,
      mercado_porcentaje: 55,
      intervalo_texto: "Entre 59 % y 68 %",
    },
    ventaja: {
      puntos: 7,
      texto: "Ventaja estimada: 7 puntos",
    },
    riesgo: { nivel: "MEDIO", texto: "El movimiento puede cambiar con rapidez." },
    calidad_datos: { nivel: "BUENA", texto: "Los datos están actualizados." },
    razones: ["La probabilidad estimada supera claramente la probabilidad actual del mercado."],
    actualizado_en: "2026-01-01T11:00:00Z",
    aviso: TEXTOS.avisoRiesgo,
  };
}

function stubFetch(decisionResponse: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/decisions/latest")) {
        return { ok: true, json: async () => decisionResponse } as Response;
      }
      return { ok: true, json: async () => ESTADO_SISTEMA } as Response;
    }),
  );
}

function renderConCliente() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <PaginaPrincipal />
    </QueryClientProvider>,
  );
}

describe("PaginaPrincipal", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("muestra el nombre de la aplicación", async () => {
    stubFetch(SIN_MERCADOS);
    renderConCliente();
    expect(screen.getByText(TEXTOS.nombreApp)).toBeInTheDocument();
    await screen.findByText(TEXTOS.sinMercadosCompatibles);
  });

  it("muestra el aviso de riesgo cuando no hay mercados compatibles", async () => {
    stubFetch(SIN_MERCADOS);
    renderConCliente();
    await screen.findByText(TEXTOS.avisoRiesgo);
  });

  it("muestra el estado de deriva del sistema", async () => {
    stubFetch(SIN_MERCADOS);
    renderConCliente();
    await screen.findByText(`${TEXTOS.estadoDeriva}: SIN CAMBIOS RELEVANTES`);
  });

  it("muestra la decisión completa cuando el backend la entrega", async () => {
    stubFetch(decisionCompleta());
    renderConCliente();

    await screen.findByText("SUBE");
    // El nombre interno del mercado de Kalshi nunca debe mostrarse — en su
    // lugar, un encabezado profesional fijo.
    expect(screen.queryByText("¿Bitcoin estará por encima de $100,000?")).not.toBeInTheDocument();
    expect(screen.getByText(TEXTOS.tituloAnalisisEtiqueta)).toBeInTheDocument();
    expect(screen.getByText(TEXTOS.tituloAnalisisDescripcion)).toBeInTheDocument();
    expect(screen.getByText(/En este mercado favorece: SÍ/)).toBeInTheDocument();
    expect(screen.getByText(/Probabilidad estimada: 64 %/)).toBeInTheDocument();
    expect(screen.getByText(/Probabilidad del mercado: 55 %/)).toBeInTheDocument();
    expect(screen.getByText("Ventaja estimada: 7 puntos")).toBeInTheDocument();
    expect(screen.getByText(/Riesgo: MEDIO/)).toBeInTheDocument();
    expect(screen.getByText(/Calidad de datos: BUENA/)).toBeInTheDocument();
    expect(screen.getByText(TEXTOS.avisoRiesgo)).toBeInTheDocument();
  });

  it("las razones están ocultas hasta hacer clic en 'Ver por qué'", async () => {
    stubFetch(decisionCompleta());
    renderConCliente();
    await screen.findByText("SUBE");

    const razonTexto = "La probabilidad estimada supera claramente la probabilidad actual del mercado.";
    expect(screen.queryByText(razonTexto)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: TEXTOS.verPorQue }));
    expect(await screen.findByText(razonTexto)).toBeInTheDocument();
  });

  it("no contiene texto en inglés no autorizado (sin mercados)", async () => {
    stubFetch(SIN_MERCADOS);
    const { container } = renderConCliente();
    await screen.findByText(TEXTOS.sinMercadosCompatibles);

    const textoVisible = container.textContent ?? "";
    const terminosProhibidos = ["Loading", "Error", "Buy", "Sell", "Retry", "Settings"];
    for (const termino of terminosProhibidos) {
      expect(textoVisible).not.toContain(termino);
    }
  });

  it("no contiene texto en inglés no autorizado (con decisión completa)", async () => {
    stubFetch(decisionCompleta());
    const { container } = renderConCliente();
    await screen.findByText("SUBE");

    const textoVisible = container.textContent ?? "";
    const terminosProhibidos = ["Loading", "Error", "Buy", "Sell", "Retry", "Settings", "UP", "OPEN"];
    for (const termino of terminosProhibidos) {
      expect(textoVisible).not.toContain(termino);
    }
  });
});
