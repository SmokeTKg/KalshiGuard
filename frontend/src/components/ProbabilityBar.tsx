import type { CSSProperties } from "react";

interface ProbabilityBarProps {
  porcentaje: number;
  color?: "primary" | "neutral";
}

export function ProbabilityBar({ porcentaje, color = "primary" }: ProbabilityBarProps) {
  const acotado = Math.min(100, Math.max(0, porcentaje));
  const relleno = color === "neutral" ? "var(--color-text-faint)" : "var(--color-primary)";
  const estilo = { "--pct": `${acotado}%`, "--fill": relleno } as CSSProperties;
  return (
    <div className="prob-bar" aria-hidden="true" style={estilo}>
      <div className="prob-bar__fill" />
    </div>
  );
}
