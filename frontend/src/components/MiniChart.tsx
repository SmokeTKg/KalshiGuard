/** Mini gráfico de precio de Bitcoin (SVG, sin librería de gráficos ni datos
 * inventados): dibuja exactamente la serie de precios que entrega
 * `GET /bitcoin/resumen` (`serie_precios`, velas de 1 minuto ya persistidas
 * por la ingesta). El color de la línea es un derivado puramente visual del
 * primer y último precio de la MISMA serie real (sube/baja) — no es una
 * señal nueva, solo un estilo. Si todavía no hay suficiente historial (menos
 * de 2 puntos), se muestra un mensaje honesto en vez de un gráfico vacío o
 * inventado. */

import { useId, useMemo } from "react";

import { TEXTOS } from "../content/textos";
import type { PuntoPrecio } from "../types/bitcoin";

interface MiniChartProps {
  puntos: PuntoPrecio[];
  ancho?: number;
  alto?: number;
}

const PADDING_Y = 6;

export function MiniChart({ puntos, ancho = 640, alto = 96 }: MiniChartProps) {
  const gradientId = useId();

  const trazado = useMemo(() => {
    const primerPrecio = puntos[0]?.precio;
    const ultimoPrecio = puntos[puntos.length - 1]?.precio;
    if (puntos.length < 2 || primerPrecio === undefined || ultimoPrecio === undefined) {
      return null;
    }
    const precios = puntos.map((punto) => punto.precio);
    const minimo = Math.min(...precios);
    const maximo = Math.max(...precios);
    const rango = maximo - minimo || 1;

    const coordenadas = puntos.map((punto, indice) => {
      const x = (indice / (puntos.length - 1)) * ancho;
      const y = PADDING_Y + (1 - (punto.precio - minimo) / rango) * (alto - PADDING_Y * 2);
      return { x, y };
    });

    const ultimo = coordenadas[coordenadas.length - 1];
    if (!ultimo) {
      return null;
    }

    const lineaPuntos = coordenadas.map((c) => `${c.x.toFixed(2)},${c.y.toFixed(2)}`).join(" ");
    const areaPuntos = `0,${alto} ${lineaPuntos} ${ancho},${alto}`;
    const subiendo = ultimoPrecio >= primerPrecio;

    return { lineaPuntos, areaPuntos, subiendo, ultimo };
  }, [puntos, ancho, alto]);

  if (!trazado) {
    return (
      <div className="mini-chart mini-chart--vacio">
        <p>{TEXTOS.graficoSinDatosSuficientes}</p>
      </div>
    );
  }

  const tono = trazado.subiendo ? "success" : "danger";

  return (
    <div className="mini-chart">
      <svg
        className={`mini-chart__svg mini-chart__svg--${tono}`}
        viewBox={`0 0 ${ancho} ${alto}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={TEXTOS.graficoPrecioTitulo}
      >
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="currentColor" stopOpacity="0.28" />
            <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
        </defs>
        <polygon points={trazado.areaPuntos} fill={`url(#${gradientId})`} stroke="none" />
        <polyline
          points={trazado.lineaPuntos}
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx={trazado.ultimo.x} cy={trazado.ultimo.y} r={3.5} fill="currentColor" />
      </svg>
    </div>
  );
}
