/** Gráfico de precio de Bitcoin en tiempo real (SVG, sin librería de
 * gráficos ni datos inventados): dibuja la serie ya recortada a una ventana
 * reciente real (`prepararSeriePrecio`, velas persistidas por el backend +
 * stream en vivo de Binance). El eje X se ubica según el INSTANTE REAL de
 * cada punto, no por índice.
 *
 * El `viewBox` se recalcula con `ResizeObserver` para que sus unidades
 * coincidan exactamente con los píxeles CSS reales del contenedor: sin esto,
 * `preserveAspectRatio="none"` escala X e Y con factores distintos cuando la
 * proporción del viewBox no coincide con la del contenedor renderizado,
 * deformando el trazo (grosor de línea desigual, aspecto "dentado") aunque
 * el SVG en sí siga siendo vectorial. Con el viewBox = tamaño real, la
 * escala es 1:1 y el trazo se ve nítido a cualquier resolución.
 *
 * Si todavía no hay al menos 2 puntos reales, se muestra un estado honesto
 * (carga, error o historial insuficiente) en vez de un gráfico vacío o
 * inventado. */

import type { PointerEvent as ReactPointerEvent } from "react";
import { useEffect, useId, useMemo, useRef, useState } from "react";

import { TEXTOS } from "../content/textos";
import type { PuntoPrecio } from "../types/bitcoin";

interface MiniChartProps {
  puntos: PuntoPrecio[];
  cargando?: boolean;
  error?: boolean;
}

const PADDING_Y = 16;
const DIMENSIONES_INICIALES = { ancho: 640, alto: 280 };

function formatearPrecioCorto(precio: number): string {
  return precio.toLocaleString("es", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

function formatearHoraPunto(tiempoIso: string): string {
  return new Date(tiempoIso).toLocaleTimeString("es", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function MiniChart({ puntos, cargando = false, error = false }: MiniChartProps) {
  const gradientId = useId();
  const contenedorRef = useRef<HTMLDivElement>(null);
  const [dimensiones, setDimensiones] = useState(DIMENSIONES_INICIALES);
  const [indiceHover, setIndiceHover] = useState<number | null>(null);

  useEffect(() => {
    const contenedor = contenedorRef.current;
    // jsdom (entorno de pruebas) no implementa ResizeObserver: se queda
    // honestamente con el tamaño inicial en vez de lanzar una excepción.
    if (!contenedor || typeof ResizeObserver === "undefined") {
      return;
    }
    const observador = new ResizeObserver((entradas) => {
      const entrada = entradas[0];
      if (!entrada) {
        return;
      }
      const { width, height } = entrada.contentRect;
      if (width <= 0 || height <= 0) {
        return;
      }
      setDimensiones((anterior) =>
        Math.abs(anterior.ancho - width) < 1 && Math.abs(anterior.alto - height) < 1
          ? anterior
          : { ancho: width, alto: height },
      );
    });
    observador.observe(contenedor);
    return () => observador.disconnect();
  }, []);

  const { ancho, alto } = dimensiones;

  const trazado = useMemo(() => {
    if (puntos.length < 2) {
      return null;
    }

    const tiempos = puntos.map((punto) => new Date(punto.tiempo).getTime());
    const precios = puntos.map((punto) => punto.precio);

    const primerPrecio = precios[0];
    const ultimoPrecio = precios[precios.length - 1];
    const tMin = tiempos[0];
    const tMax = tiempos[tiempos.length - 1];
    if (
      primerPrecio === undefined ||
      ultimoPrecio === undefined ||
      tMin === undefined ||
      tMax === undefined
    ) {
      return null;
    }

    const minimo = Math.min(...precios);
    const maximo = Math.max(...precios);
    const rango = maximo - minimo || 1;
    const rangoTiempo = tMax - tMin || 1;

    const coordenadas = puntos.map((_punto, indice) => {
      const instante = tiempos[indice] ?? tMin;
      const precio = precios[indice] ?? primerPrecio;
      const x = ((instante - tMin) / rangoTiempo) * ancho;
      const y = PADDING_Y + (1 - (precio - minimo) / rango) * (alto - PADDING_Y * 2);
      return { x, y };
    });

    const ultimaCoordenada = coordenadas[coordenadas.length - 1];
    if (!ultimaCoordenada) {
      return null;
    }

    const lineaPuntos = coordenadas.map((c) => `${c.x.toFixed(2)},${c.y.toFixed(2)}`).join(" ");
    const areaPuntos = `0,${alto} ${lineaPuntos} ${ancho},${alto}`;
    const subiendo = ultimoPrecio >= primerPrecio;

    return { coordenadas, ultimaCoordenada, lineaPuntos, areaPuntos, subiendo };
  }, [puntos, ancho, alto]);

  if (error) {
    return (
      <div className="mini-chart mini-chart--vacio" role="status" ref={contenedorRef}>
        <p>{TEXTOS.graficoError}</p>
      </div>
    );
  }

  if (!trazado) {
    return (
      <div className="mini-chart mini-chart--vacio" role="status" ref={contenedorRef}>
        {cargando && <span className="spinner" aria-hidden="true" />}
        <p>{cargando ? TEXTOS.graficoCargando : TEXTOS.graficoSinDatosSuficientes}</p>
      </div>
    );
  }

  const trazadoListo = trazado;
  const tono = trazadoListo.subiendo ? "success" : "danger";
  const puntoHover = indiceHover !== null ? (puntos[indiceHover] ?? null) : null;
  const coordenadaHover = indiceHover !== null ? (trazadoListo.coordenadas[indiceHover] ?? null) : null;
  const coordenadaMarcador = coordenadaHover ?? trazadoListo.ultimaCoordenada;

  function manejarMovimiento(evento: ReactPointerEvent<SVGSVGElement>): void {
    const rect = evento.currentTarget.getBoundingClientRect();
    if (rect.width === 0) {
      return;
    }
    const xRelativo = ((evento.clientX - rect.left) / rect.width) * ancho;
    let masCercano = 0;
    let distanciaMinima = Number.POSITIVE_INFINITY;
    trazadoListo.coordenadas.forEach((coordenada, indice) => {
      const distancia = Math.abs(coordenada.x - xRelativo);
      if (distancia < distanciaMinima) {
        distanciaMinima = distancia;
        masCercano = indice;
      }
    });
    setIndiceHover(masCercano);
  }

  return (
    <div className="mini-chart" ref={contenedorRef}>
      <span className="mini-chart__rango">{TEXTOS.graficoRangoEtiqueta}</span>
      <svg
        className={`mini-chart__svg mini-chart__svg--${tono}`}
        viewBox={`0 0 ${ancho} ${alto}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={TEXTOS.graficoPrecioTitulo}
        onPointerMove={manejarMovimiento}
        onPointerLeave={() => setIndiceHover(null)}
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
          strokeWidth={2.25}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {coordenadaHover && (
          <line
            className="mini-chart__guia"
            x1={coordenadaHover.x}
            x2={coordenadaHover.x}
            y1={0}
            y2={alto}
          />
        )}
        <circle cx={coordenadaMarcador.x} cy={coordenadaMarcador.y} r={3.5} fill="currentColor" />
      </svg>
      {puntoHover && coordenadaHover && (
        <div
          className="mini-chart__tooltip"
          style={{ left: `${Math.min(96, Math.max(4, (coordenadaHover.x / ancho) * 100))}%` }}
        >
          <strong>{formatearPrecioCorto(puntoHover.precio)}</strong>
          <span>{formatearHoraPunto(puntoHover.tiempo)}</span>
        </div>
      )}
    </div>
  );
}
