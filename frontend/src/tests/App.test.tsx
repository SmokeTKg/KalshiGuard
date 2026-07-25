/** Puente entre la detección de una evaluación nueva y el aviso visual.
 *
 * La deduplicación en sí se prueba en `alertas.test.ts`; aquí se comprueba
 * que una evaluación nueva llega efectivamente a la pila de avisos, que no
 * se duplica, y que un estado no operable no se anuncia como si lo fuera. */

import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App, queryClient } from "../app/App";
import type { DecisionPresentacion } from "../types/presentacion";

const CLAVE_ULTIMA_VISTA = "kalshiguard.alertas.ultima_evaluacion_vista";

const ESTADO = {
  kalshi_conectado: true,
  binance_conectado: true,
  datos_actualizados: true,
  modelo: "VALIDACIÓN EN CURSO",
  deriva: "SIN CAMBIOS RELEVANTES",
  ultima_actualizacion: "2026-07-25T00:44:00Z",
  evaluacion_minutos: [14, 29, 44, 59],
};

function decision(sobrescrituras: Partial<DecisionPresentacion> = {}): DecisionPresentacion {
  return {
    mercado: {
      id: "KXBTC-TEST",
      pregunta: "Bitcoin price range on Jul 25, 2026?",
      estado: "ABIERTO",
      cierre: "2026-07-25T21:00:00Z",
      tiempo_restante_segundos: 3600,
    },
    resultado: {
      codigo: "NO OPERAR",
      titulo: "No conviene operar",
      lado_favorecido: null,
      resumen: "No existe una ventaja suficiente en este momento.",
    },
    probabilidad: { estimada_porcentaje: 64, mercado_porcentaje: 55, intervalo_texto: null },
    ventaja: null,
    motor_origen: "Motor inicial",
    aprendizaje_estado: "Validación en curso",
    riesgo: { nivel: "MEDIO", texto: "" },
    calidad_datos: { nivel: "BUENA", texto: "" },
    razones: [],
    // Minuto 44: un ciclo programado real.
    actualizado_en: "2026-07-25T00:44:01Z",
    aviso: "",
    ...sobrescrituras,
  };
}

function stubFetch(d: DecisionPresentacion) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      const cuerpo = url.includes("/decisions/latest")
        ? d
        : url.includes("/bitcoin/resumen")
          ? { simbolo: "BTCUSDT", precio_actual: 64000, variacion_24h_porcentaje: 0, actualizado_en: null, serie_precios: [] }
          : url.includes("/kalshi/resumen")
            ? { disponible: false }
            : url.includes("/decisions/history")
              ? { decisiones: [] }
              : ESTADO;
      return { ok: true, json: async () => cuerpo } as Response;
    }),
  );
}

describe("Puente de avisos de App", () => {
  beforeEach(() => {
    // La aplicación usa un cliente de consultas único; sin vaciarlo, un caso
    // reutilizaría la decisión ya cacheada por el anterior.
    queryClient.clear();
    // Sin una clave previa, la primera carga se considera "estado con el que
    // el usuario abrió la app" y no dispara nada. Se siembra una antigua para
    // que la evaluación actual cuente como nueva.
    localStorage.setItem(CLAVE_ULTIMA_VISTA, "KXBTC-VIEJO::2020-01-01T00:00:00Z");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  /** Se consulta por el aviso concreto en vez de por `role`, porque otros
   * elementos legítimos de la página (el estado vacío de la gráfica) también
   * usan `role="status"`. El rol y `aria-live` sí se comprueban sobre el
   * aviso ya localizado. */
  async function esperarAviso(): Promise<HTMLElement> {
    await waitFor(() => expect(document.querySelector(".toast")).not.toBeNull());
    return document.querySelector(".toast") as HTMLElement;
  }

  it("muestra un aviso compacto cuando llega una evaluación nueva", async () => {
    stubFetch(decision());
    render(<App />);

    const aviso = await esperarAviso();
    expect(aviso).toHaveTextContent("NO OPERAR");
    expect(aviso).toHaveTextContent("No existe una ventaja suficiente");
    // Un estado no operable se anuncia con cortesía, nunca como alerta.
    expect(aviso).toHaveAttribute("role", "status");
    expect(aviso).toHaveAttribute("aria-live", "polite");
  });

  it("no muestra ningún aviso si la evaluación ya se había visto", async () => {
    const d = decision();
    localStorage.setItem(CLAVE_ULTIMA_VISTA, `${d.mercado.id}::${d.actualizado_en}`);
    stubFetch(d);
    render(<App />);

    await screen.findByText("Análisis para la próxima resolución");
    await waitFor(() => expect(document.querySelector(".toast")).toBeNull());
  });

  it("anuncia una señal operable como alerta y con su confianza", async () => {
    stubFetch(
      decision({
        resultado: {
          codigo: "SUBE",
          titulo: "Se espera una subida",
          lado_favorecido: "SÍ",
          resumen: "Impulso comprador consistente.",
        },
      }),
    );
    render(<App />);

    const aviso = await esperarAviso();
    expect(aviso).toHaveTextContent("SUBE");
    expect(aviso).toHaveTextContent("64 %");
    expect(aviso).toHaveAttribute("role", "alert");
    expect(aviso).toHaveAttribute("aria-live", "assertive");
  });

  it("nunca deja el aviso como una ventana bloqueante sobre la interfaz", async () => {
    stubFetch(decision());
    render(<App />);
    await esperarAviso();

    // No hay modal ni fondo oscurecido: la página sigue siendo utilizable.
    expect(document.querySelector(".panel-fondo")).toBeNull();
    expect(screen.getByText("Análisis para la próxima resolución")).toBeInTheDocument();
  });
});
