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

  it("muestra la decisión operativa del motor, no el estado del aprendizaje", async () => {
    stubFetch(decision());
    renderizar();

    // La decisión real domina; "Validación en curso" solo puede aparecer como
    // información secundaria del aprendizaje.
    expect(await screen.findAllByText("NO OPERAR")).not.toHaveLength(0);
    // "Motor inicial" aparece a propósito en dos sitios: el pie de la tarjeta
    // de decisión y la franja de estado del sistema.
    expect(screen.getAllByText("Motor inicial").length).toBeGreaterThan(0);
    expect(screen.getByText("Validación en curso")).toBeInTheDocument();
    expect(screen.queryByText("VALIDACIÓN EN CURSO")).not.toBeInTheDocument();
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

    expect(await screen.findByText("Bitcoin price range on Jul 24, 2026?")).toBeInTheDocument();
    expect(screen.getByText("KXBTC-26JUL2417-T74499.99")).toBeInTheDocument();
  });

  it("sustituye los datos de Kalshi sin actividad por un aviso, no por una rejilla de ceros", async () => {
    stubFetch(decision());
    renderizar();
    await screen.findAllByText("NO OPERAR");

    expect(
      screen.getByText(/Datos de mercado de Kalshi no disponibles o sin actividad suficiente/i),
    ).toBeInTheDocument();
    expect(screen.queryByText("Precio SÍ")).not.toBeInTheDocument();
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
