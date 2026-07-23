/** Insignia genérica para niveles cerrados que no son el código de decisión
 * principal: riesgo (BAJO/MEDIO/ALTO), calidad de datos
 * (BUENA/ACEPTABLE/INSUFICIENTE) e historial (ACERTADA/INCORRECTA/PENDIENTE/
 * ABSTENCIÓN/PENDIENTE). Puramente visual, mismo principio que `EstadoBadge`. */

import type { Tono } from "./EstadoBadge";

const MAPA_TONO: Record<string, Tono> = {
  BAJO: "success",
  BUENA: "success",
  ACERTADA: "success",
  MEDIO: "warning",
  ACEPTABLE: "warning",
  ABSTENCION: "warning",
  ABSTENCIÓN: "warning",
  ALTO: "danger",
  INSUFICIENTE: "danger",
  INCORRECTA: "danger",
  PENDIENTE: "info",
};

export function nivelTono(nivel: string): Tono {
  return MAPA_TONO[nivel.toUpperCase()] ?? "neutral";
}

interface NivelBadgeProps {
  nivel: string;
}

export function NivelBadge({ nivel }: NivelBadgeProps) {
  const tono = nivelTono(nivel);
  return <span className={`badge badge--${tono}`}>{nivel}</span>;
}
