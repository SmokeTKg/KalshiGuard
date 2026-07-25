/** Encabezado fijo: identidad, reloj, cuenta atrás hasta la próxima
 * evaluación, control de alertas y navegación. Deliberadamente no repite el
 * estado de Binance ni de Kalshi — eso vive en el resumen del mercado y en la
 * franja de estado del sistema. */

import { IconCalendario, IconCampana, IconCampanaApagada, IconEscudo, IconReloj } from "./icons";
import { TEXTOS } from "../content/textos";
import type { Vista } from "../types/vista";

interface EncabezadoProps {
  vista: Vista;
  onCambiarVista: (vista: Vista) => void;
  hora: string;
  proximaEvaluacion: string | null;
  alertas: {
    silenciadas: boolean;
    bloqueadas: boolean;
    onAlternar: () => void;
  };
}

export function Encabezado({
  vista,
  onCambiarVista,
  hora,
  proximaEvaluacion,
  alertas,
}: EncabezadoProps) {
  const etiquetaAlertas = alertas.bloqueadas
    ? TEXTOS.alertasBloqueadas
    : alertas.silenciadas
      ? TEXTOS.alertasSilenciadas
      : TEXTOS.alertasActivadas;

  const claseAlertas = alertas.bloqueadas
    ? "control-alertas control-alertas--bloqueadas"
    : alertas.silenciadas
      ? "control-alertas"
      : "control-alertas control-alertas--activas";

  return (
    <header className="encabezado">
      <div className="contenedor encabezado__fila">
        <div className="encabezado__marca">
          <span className="encabezado__logo">
            <IconEscudo />
          </span>
          <span className="encabezado__titulo">
            <span className="encabezado__nombre">{TEXTOS.app}</span>
            <span className="encabezado__lema">{TEXTOS.lema}</span>
          </span>
        </div>

        <div className="encabezado__meta">
          <span className="encabezado__dato">
            <IconReloj />
            <strong className="numero">{hora}</strong>
          </span>
          {proximaEvaluacion && (
            <span className="encabezado__dato encabezado__dato--evaluacion">
              <IconCalendario />
              {TEXTOS.proximaEvaluacion} <strong className="numero">{proximaEvaluacion}</strong>
            </span>
          )}
          <button
            type="button"
            className={claseAlertas}
            onClick={alertas.onAlternar}
            title={TEXTOS.activarAlertas}
            aria-pressed={!alertas.silenciadas}
          >
            {alertas.silenciadas || alertas.bloqueadas ? <IconCampanaApagada /> : <IconCampana />}
            <span>{etiquetaAlertas}</span>
          </button>
        </div>

        <nav className="encabezado__nav" aria-label={TEXTOS.app}>
          <button
            type="button"
            className="nav-boton"
            onClick={() => onCambiarVista("inicio")}
            aria-current={vista === "inicio"}
          >
            {TEXTOS.inicio}
          </button>
          <button
            type="button"
            className="nav-boton"
            onClick={() => onCambiarVista("historial")}
            aria-current={vista === "historial"}
          >
            {TEXTOS.historial}
          </button>
        </nav>
      </div>
    </header>
  );
}
