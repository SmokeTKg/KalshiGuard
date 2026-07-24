import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { AlertaEvaluacion } from "../components/AlertaEvaluacion";
import { ControlAlertas } from "../components/ControlAlertas";
import { IconClock, IconShield } from "../components/icons";
import { TEXTOS } from "../content/textos";
import { useAlertaNuevaEvaluacion } from "../hooks/useAlertaNuevaEvaluacion";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";
import { useNotificacionesSistema } from "../hooks/useNotificacionesSistema";
import { useSonidoAlerta } from "../hooks/useSonidoAlerta";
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
  const tieneMinutos = minutos && minutos.length > 0;
  const proxima = tieneMinutos ? proximaEvaluacion(minutos, ahora) : null;
  const restante = proxima ? formatearRestante(proxima.getTime() - ahora.getTime()) : null;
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
      {restante && proxima && (
        <span className="app-header__status-text app-header__status-text--muted">
          {TEXTOS.proximaEvaluacion} <strong>{restante}</strong> ({TEXTOS.minutoEtiqueta}{" "}
          {proxima.getMinutes()})
        </span>
      )}
    </div>
  );
}

/** Compone el sistema de alertas completo (detección + sonido +
 * notificaciones). No renderiza nada por sí mismo — vive en `App`, por
 * encima de las páginas ruteadas, para que cambiar de sección o recargar la
 * página nunca repita la misma alerta (las mismas queries de TanStack Query
 * que ya usan las páginas, deduplicadas por clave). */
function useSistemaDeAlertas() {
  const { data: decision } = useDecisionPresentation();
  const { data: estado } = useEstadoSistema();
  const sonido = useSonidoAlerta();
  const notificaciones = useNotificacionesSistema();

  const { alerta, cerrarAlerta } = useAlertaNuevaEvaluacion({
    decision,
    minutosEsperados: estado?.evaluacion_minutos,
    reproducirSonido: sonido.reproducir,
    notificar: notificaciones.notificar,
    permisoNotificaciones: notificaciones.permiso,
  });

  return {
    alerta,
    cerrarAlerta,
    bloqueado: notificaciones.permiso === "denied",
    silenciado: sonido.silenciado,
    activar: () => {
      sonido.activar();
      notificaciones.solicitarPermiso();
      sonido.alternarSilencio();
    },
  };
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppInterior />
    </QueryClientProvider>
  );
}

/** Todo lo que depende de TanStack Query (incluido `useSistemaDeAlertas`)
 * debe vivir en un componente hijo de `QueryClientProvider`, nunca en `App`
 * mismo: los hooks se ejecutan en el árbol del componente que los llama, no
 * en el que renderiza el Provider como hijo JSX. */
function AppInterior() {
  const [vista, setVista] = useState<Vista>("inicio");
  const alertas = useSistemaDeAlertas();

  return (
    <>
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

          <ControlAlertas
            bloqueado={alertas.bloqueado}
            silenciado={alertas.silenciado}
            onClick={alertas.activar}
          />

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
      {alertas.alerta && <AlertaEvaluacion decision={alertas.alerta} onCerrar={alertas.cerrarAlerta} />}
      {vista === "inicio" ? <PaginaPrincipal /> : <PaginaHistorial />}
    </>
  );
}
