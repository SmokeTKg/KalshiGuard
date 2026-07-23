import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

import { IconShield } from "../components/icons";
import { TEXTOS } from "../content/textos";
import { PaginaHistorial } from "../pages/PaginaHistorial";
import { PaginaPrincipal } from "../pages/PaginaPrincipal";

const queryClient = new QueryClient();

type Vista = "inicio" | "historial";

export function App() {
  const [vista, setVista] = useState<Vista>("inicio");

  return (
    <QueryClientProvider client={queryClient}>
      <header className="app-header">
        <div className="app-header__inner">
          <div className="app-header__brand">
            <span className="app-header__brand-icon">
              <IconShield />
            </span>
            {TEXTOS.nombreApp}
            <span className="app-header__subtitle">{TEXTOS.subtitulo}</span>
          </div>
          <nav className="app-nav">
            <button
              type="button"
              className="app-nav__button"
              onClick={() => setVista("inicio")}
              aria-current={vista === "inicio"}
            >
              {TEXTOS.navInicio}
            </button>
            <button
              type="button"
              className="app-nav__button"
              onClick={() => setVista("historial")}
              aria-current={vista === "historial"}
            >
              {TEXTOS.navHistorial}
            </button>
          </nav>
        </div>
      </header>
      {vista === "inicio" ? <PaginaPrincipal /> : <PaginaHistorial />}
    </QueryClientProvider>
  );
}
