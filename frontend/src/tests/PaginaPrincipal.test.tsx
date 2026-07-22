import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TEXTOS } from "../content/textos";
import { PaginaPrincipal } from "../pages/PaginaPrincipal";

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
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          kalshi_conectado: false,
          binance_conectado: false,
          datos_actualizados: false,
          modelo: "VALIDACIÓN EN CURSO",
          ultima_actualizacion: null,
        }),
      }),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("muestra el nombre de la aplicación y el aviso de riesgo", () => {
    renderConCliente();
    expect(screen.getByText(TEXTOS.nombreApp)).toBeInTheDocument();
    expect(screen.getByText(TEXTOS.avisoRiesgo)).toBeInTheDocument();
  });

  it("no contiene texto en inglés no autorizado", () => {
    const { container } = renderConCliente();
    const textoVisible = container.textContent ?? "";
    const terminosProhibidos = ["Loading", "Error", "Buy", "Sell", "Retry", "Settings"];
    for (const termino of terminosProhibidos) {
      expect(textoVisible).not.toContain(termino);
    }
  });
});
