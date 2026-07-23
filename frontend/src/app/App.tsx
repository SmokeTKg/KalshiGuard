import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

import { TEXTOS } from "../content/textos";
import { PaginaHistorial } from "../pages/PaginaHistorial";
import { PaginaPrincipal } from "../pages/PaginaPrincipal";

const queryClient = new QueryClient();

type Vista = "inicio" | "historial";

export function App() {
  const [vista, setVista] = useState<Vista>("inicio");

  return (
    <QueryClientProvider client={queryClient}>
      <nav>
        <button type="button" onClick={() => setVista("inicio")} aria-current={vista === "inicio"}>
          {TEXTOS.navInicio}
        </button>
        <button
          type="button"
          onClick={() => setVista("historial")}
          aria-current={vista === "historial"}
        >
          {TEXTOS.navHistorial}
        </button>
      </nav>
      {vista === "inicio" ? <PaginaPrincipal /> : <PaginaHistorial />}
    </QueryClientProvider>
  );
}
