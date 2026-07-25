/** Primitivas visuales reutilizables del sistema de diseño. Todo lo que se
 * repite en más de un sitio (tarjeta, insignia, par etiqueta/valor, barra,
 * píldora) vive aquí, para que ninguna página vuelva a inventar su propia
 * versión con estilos sueltos. */

import type { CSSProperties, ReactNode } from "react";

import { IconAlerta, IconBaja, IconMatraz, IconPausa, IconProhibido, IconSube } from "./icons";
import { TEXTOS } from "../content/textos";
import type { Tono } from "../utils/decision";
import { tonoDecision } from "../utils/decision";

/* ------------------------------------------------------------------ Tarjeta */

interface TarjetaProps {
  children: ReactNode;
  titulo?: ReactNode;
  icono?: ReactNode;
  accion?: ReactNode;
  className?: string;
  tituloId?: string;
}

export function Tarjeta({ children, titulo, icono, accion, className, tituloId }: TarjetaProps) {
  const clases = ["tarjeta", className].filter(Boolean).join(" ");
  return (
    <section className={clases} aria-labelledby={tituloId}>
      {(titulo || accion) && (
        <header className="tarjeta__encabezado">
          {titulo && (
            <h2 className="tarjeta__titulo" id={tituloId}>
              {icono}
              {titulo}
            </h2>
          )}
          {accion}
        </header>
      )}
      {children}
    </section>
  );
}

/* ----------------------------------------------------------------- Insignia */

/** Icono correspondiente a cada decisión: refuerza el significado sin
 * depender únicamente del color (requisito de accesibilidad). */
function IconoDecision({ codigo }: { codigo: string }) {
  switch (codigo) {
    case "SUBE":
      return <IconSube />;
    case "BAJA":
      return <IconBaja />;
    case "NO OPERAR":
      return <IconPausa />;
    case "FALTAN DATOS":
      return <IconAlerta />;
    case "VALIDACIÓN EN CURSO":
      return <IconMatraz />;
    default:
      return <IconProhibido />;
  }
}

interface InsigniaDecisionProps {
  codigo: string;
  grande?: boolean;
}

export function InsigniaDecision({ codigo, grande }: InsigniaDecisionProps) {
  const clases = ["insignia", `tono-${tonoDecision(codigo)}`, grande ? "insignia--grande" : ""]
    .filter(Boolean)
    .join(" ");
  return (
    <span className={clases}>
      <IconoDecision codigo={codigo} />
      {codigo}
    </span>
  );
}

interface InsigniaProps {
  tono: Tono;
  children: ReactNode;
}

export function Insignia({ tono, children }: InsigniaProps) {
  return <span className={`insignia tono-${tono}`}>{children}</span>;
}

/* --------------------------------------------------------------------- Dato */

interface DatoProps {
  etiqueta: ReactNode;
  valor: ReactNode;
  icono?: ReactNode;
  /** `true` cuando el valor es un texto de ausencia ("No disponible") y debe
   * verse atenuado en vez de destacado como una cifra real. */
  apagado?: boolean;
  tono?: "success" | "danger";
}

export function Dato({ etiqueta, valor, icono, apagado, tono }: DatoProps) {
  const clases = [
    "dato__valor",
    apagado ? "dato__valor--apagado" : "",
    tono ? `dato__valor--${tono}` : "",
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <div className="dato">
      <span className="dato__etiqueta">
        {icono}
        {etiqueta}
      </span>
      <span className={clases}>{valor}</span>
    </div>
  );
}

/** Igual que `Dato`, pero decide solo si el valor es una ausencia. Evita que
 * cada llamador repita la comparación con `TEXTOS.noDisponible`. */
export function DatoTexto({ etiqueta, valor, icono }: { etiqueta: ReactNode; valor: string; icono?: ReactNode }) {
  return <Dato etiqueta={etiqueta} valor={valor} icono={icono} apagado={valor === TEXTOS.noDisponible} />;
}

/* -------------------------------------------------------------------- Barra */

export function Barra({ porcentaje, neutral }: { porcentaje: number; neutral?: boolean }) {
  const ancho = Math.max(0, Math.min(100, porcentaje));
  return (
    <div
      className="barra"
      role="progressbar"
      aria-valuenow={ancho}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className={`barra__relleno ${neutral ? "barra__relleno--neutral" : ""}`}
        style={{ width: `${ancho}%` }}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ Píldora */

export function Pildora({ children }: { children: ReactNode }) {
  return <span className="pildora">{children}</span>;
}

/* ------------------------------------------------- Indicador de flujo vivo */

export type EstadoFlujo = "vivo" | "atrasado" | "interrumpido" | "sin-datos";

const TONO_FLUJO: Record<EstadoFlujo, Tono> = {
  vivo: "success",
  atrasado: "warning",
  interrumpido: "warning",
  "sin-datos": "neutral",
};

const TEXTO_FLUJO: Record<EstadoFlujo, string> = {
  vivo: TEXTOS.enVivo,
  atrasado: TEXTOS.datosAtrasados,
  interrumpido: TEXTOS.conexionInterrumpida,
  "sin-datos": TEXTOS.noDisponible,
};

export function IndicadorFlujo({ estado }: { estado: EstadoFlujo }) {
  return (
    <span className={`vivo tono-${TONO_FLUJO[estado]} ${estado === "vivo" ? "vivo--activo" : ""}`}>
      <span className="vivo__punto" aria-hidden="true" />
      {TEXTO_FLUJO[estado]}
    </span>
  );
}

/* --------------------------------------------------------------- Utilidades */

/** Aplica un tono como variables CSS locales, para que un bloque entero
 * (por ejemplo la franja lateral de la tarjeta de decisión) tome el color de
 * la decisión sin escribir una clase por caso. */
export function estiloTono(tono: Tono): CSSProperties {
  return {
    "--tono": `var(--${tono})`,
    "--tono-bg": `var(--${tono}-bg)`,
    "--tono-border": `var(--${tono}-border)`,
  } as CSSProperties;
}
