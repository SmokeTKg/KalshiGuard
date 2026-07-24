/** Mapea el código de decisión (uno de los seis estados cerrados del backend,
 * `DecisionPresentationService`) a un color/ícono de presentación. Es
 * puramente visual: el propio código de texto sigue siendo exactamente el
 * que entrega el backend, nunca se recalcula ni se traduce aquí. */

import type { ReactNode } from "react";

import {
  IconAlertTriangle,
  IconBan,
  IconFlask,
  IconSlashCircle,
  IconTrendDown,
  IconTrendUp,
} from "./icons";

export type Tono = "success" | "danger" | "warning" | "info" | "neutral";

interface EstadoVisual {
  tono: Tono;
  icono: ReactNode;
}

const MAPA_ESTADO: Record<string, EstadoVisual> = {
  SUBE: { tono: "success", icono: <IconTrendUp /> },
  BAJA: { tono: "danger", icono: <IconTrendDown /> },
  "NO OPERAR": { tono: "warning", icono: <IconBan /> },
  "FALTAN DATOS": { tono: "warning", icono: <IconAlertTriangle /> },
  "MERCADO NO COMPATIBLE": { tono: "neutral", icono: <IconSlashCircle /> },
  "VALIDACIÓN EN CURSO": { tono: "info", icono: <IconFlask /> },
};

const TONO_POR_DEFECTO: EstadoVisual = { tono: "neutral", icono: <IconFlask /> };

export function estadoVisual(codigo: string): EstadoVisual {
  return MAPA_ESTADO[codigo] ?? TONO_POR_DEFECTO;
}

interface EstadoBadgeProps {
  codigo: string;
  tamano?: "md" | "lg";
}

export function EstadoBadge({ codigo, tamano = "md" }: EstadoBadgeProps) {
  const { tono, icono } = estadoVisual(codigo);
  const clases = ["badge", `badge--${tono}`, tamano === "lg" ? "badge--lg" : ""]
    .filter(Boolean)
    .join(" ");
  return (
    <span className={clases}>
      {icono}
      {codigo}
    </span>
  );
}
