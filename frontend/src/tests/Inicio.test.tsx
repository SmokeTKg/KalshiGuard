import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Inicio } from "../pages/Inicio";
import type { DecisionPresentacion } from "../types/presentacion";

const ESTADO = {
  kalshi_conectado: true,
  binance_conectado: true,
  datos_actualizados: true,
  modelo: "VALIDACIÓN EN CURSO",
  deriva: "SIN CAMBIOS RELEVANTES",
  ultima_actualizacion: "2026-01-01T11:14:00Z",
  evaluacion_minutos: [14, 29, 44, 59],
};

const BITCOIN = {
  simbolo: "BTCUSDT",
  precio_actual: 65_400,
  variacion_24h_porcentaje: -0.42,
  actualizado_en: "2026-01-01T11:14:00Z",
  serie_precios: [],
};

const KALSHI_SIN_ACTIVIDAD = {
  disponible: true,
  mercado_id: "KXBTC-TEST",
  estado: "ABIERTO",
  precio_yes: 0,
  precio_no: 1,
  mejor_compra: 0,
  mejor_venta: 1,
  diferencial: 1,
  volumen: 0,
  liquidez: 0,
  actualizado_en: "2026-01-01T11:14:00Z",
  tiempo_restante_segundos: 3600,
};

function decision(sobrescrituras: Partial<DecisionPresentacion> = {}): DecisionPresentacion {
  return {
    mercado: {
      id: "KXBTC-26JUL2417-T74499.99",
      pregunta: "Bitcoin price range on Jul 24, 2026?",
      estado: "ABIERTO",
      cierre: "2026-01-01T12:00:00Z",
      tiempo_restante_segundos: 3600,
    },
    resultado: {
      codigo: "NO OPERAR",
      titulo: "No conviene operar",
      lado_favorecido: null,
      resumen: "No existe una ventaja suficiente en este momento.",
    },
    probabilidad: { estimada_porcentaje: 64, mercado_porcentaje: 55, intervalo_texto: "Entre 59 % y 68 %" },
    ventaja: { puntos: -13.3, texto: "Ventaja estimada: -13.3 puntos" },
    motor_origen: "Motor inicial",
    aprendizaje_estado: "Validación en curso",
    riesgo: { nivel: "MEDIO", texto: "El movimiento puede cambiar con rapidez." },
    calidad_datos: { nivel: "ACEPTABLE", texto: "Los datos son utilizables." },
    razones: ["La diferencia con el mercado es demasiado pequeña."],
    actualizado_en: "2026-01-01T11:14:00Z",
    aviso: "Esta herramienta ofrece análisis probabilístico.",
    ...sobrescrituras,
  };
}

function stubFetch(decisionResponse: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      const cuerpo = url.includes("/decisions/latest")
        ? decisionResponse
        : url.includes("/bitcoin/resumen")
          ? BITCOIN
          : url.includes("/kalshi/resumen")
            ? KALSHI_SIN_ACTIVIDAD
            : ESTADO;
      return { ok: true, json: async () => cuerpo } as Response;
    }),
  );
}

function renderizar() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Inicio proximaEvaluacion="04:12" />
    </QueryClientProvider>,
  );
}

describe("Inicio", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("muestra la decisión operativa y deja fuera motor y aprendizaje", async () => {
    stubFetch(decision());
    const { container } = renderizar();

    expect(await screen.findAllByText("NO OPERAR")).not.toHaveLength(0);
    // Nunca como decisión principal.
    expect(screen.queryByText("VALIDACIÓN EN CURSO")).not.toBeInTheDocument();
    // El motor y el estado del aprendizaje son información secundaria: viven
    // en "Ver detalles", no en la pantalla principal.
    const texto = container.textContent ?? "";
    expect(texto).not.toContain("Motor inicial");
    expect(texto).not.toContain("Validación en curso");
  });

  it("no muestra el título interno de Kalshi ni su identificador en la vista principal", async () => {
    stubFetch(decision());
    const { container } = renderizar();
    await screen.findAllByText("NO OPERAR");

    const texto = container.textContent ?? "";
    expect(texto).not.toContain("Bitcoin price range on Jul 24, 2026?");
    expect(texto).not.toContain("KXBTC-26JUL2417-T74499.99");
  });

  it("expone el detalle técnico solo al abrir el panel de detalles", async () => {
    stubFetch(decision());
    renderizar();
    await screen.findAllByText("NO OPERAR");

    fireEvent.click(screen.getByRole("button", { name: /Ver detalles/i }));

    const panel = await screen.findByRole("dialog");
    expect(panel).toHaveTextContent("Bitcoin price range on Jul 24, 2026?");
    expect(panel).toHaveTextContent("KXBTC-26JUL2417-T74499.99");
    // Motor, aprendizaje y ventaja se movieron aquí desde la pantalla principal.
    expect(panel).toHaveTextContent("Motor inicial");
    expect(panel).toHaveTextContent("Validación en curso");
    expect(panel).toHaveTextContent("en contra de operar");
  });

  it("oculta por completo la sección de Kalshi cuando no hay actividad", async () => {
    stubFetch(decision());
    const { container } = renderizar();
    await screen.findAllByText("NO OPERAR");

    // Ni la rejilla de ceros ni una tarjeta que solo diga que no hay datos:
    // la ausencia de la sección ya evita el ruido visual.
    expect(screen.queryByText("Precio SÍ")).not.toBeInTheDocument();
    expect(container.querySelector(".franja--kalshi")).toBeNull();
    expect(container.textContent ?? "").not.toContain("Sin actividad suficiente");
  });

  it("no reserva ningún espacio para la gráfica eliminada", async () => {
    stubFetch(decision());
    const { container } = renderizar();
    await screen.findAllByText("NO OPERAR");

    expect(container.querySelector(".grafica__lienzo")).toBeNull();
    expect(container.querySelector("canvas")).toBeNull();
    expect(container.textContent ?? "").not.toContain("Últimos 15 minutos");
  });

  it("muestra 'No disponible' en vez de un 0 % inventado cuando no hay probabilidad", async () => {
    stubFetch(
      decision({
        probabilidad: { estimada_porcentaje: null, mercado_porcentaje: null, intervalo_texto: null },
      }),
    );
    renderizar();
    await screen.findAllByText("NO OPERAR");

    expect(screen.getAllByText("No disponible").length).toBeGreaterThan(0);
    expect(screen.queryByText("0 %")).not.toBeInTheDocument();
  });

  it("no filtra texto en inglés a la interfaz", async () => {
    stubFetch(decision());
    const { container } = renderizar();
    await screen.findAllByText("NO OPERAR");

    const texto = container.textContent ?? "";
    for (const prohibido of ["Loading", "Error", "OPEN", "MISSING_DATA", "undefined", "NaN"]) {
      expect(texto).not.toContain(prohibido);
    }
  });
});
