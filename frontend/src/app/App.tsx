import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { IconClock, IconShield } from "../components/icons";
import { TEXTOS } from "../content/textos";
import { useEstadoSistema } from "../hooks/useEstadoSistema";
import { PaginaHistorial } from "../pages/PaginaHistorial";
import { PaginaPrincipal } from "../pages/PaginaPrincipal";
import { formatearRestante, proximaEvaluacion } from "../utils/evaluacion";

const queryClient = new QueryClient();

type Vista = "inicio" | "historial";

function EstadoEncabezado() {
  // Misma query que ya usa la página principal: TanStack Query la deduplica
  // por clave, así que esto no genera ninguna solicitud de red adicional.
  const { data: estado } = useEstadoSistema();
  const [ahora, setAhora] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setAhora(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const conectado = estado?.datos_actualizados ?? false;
  const minutos = estado?.evaluacion_minutos;
  const restante =
    minutos && minutos.length > 0
      ? formatearRestante(proximaEvaluacion(minutos, ahora).getTime() - ahora.getTime())
      : null;
  const detalleConexion = estado
    ? `${TEXTOS.kalshiConectado}: ${estado.kalshi_conectado ? "Sí" : "No"} · ${TEXTOS.binanceConectado}: ${estado.binance_conectado ? "Sí" : "No"}`
    : undefined;

  return (
    <div className="app-header__status" title={detalleConexion}>
      <span className={`app-header__dot ${conectado ? "app-header__dot--ok" : "app-header__dot--off"}`} />
      <span className="app-header__status-text">
        <IconClock />
        {ahora.toLocaleTimeString("es")}
      </span>
      {restante && (
        <span className="app-header__status-text app-header__status-text--muted">
          {TEXTOS.proximaEvaluacion} <strong>{restante}</strong>
        </span>
      )}
    </div>
  );
}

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
            <span className="app-header__brand-text">
              {TEXTOS.nombreApp}
              <span className="app-header__subtitle">{TEXTOS.subtitulo}</span>
            </span>
          </div>

          <EstadoEncabezado />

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
