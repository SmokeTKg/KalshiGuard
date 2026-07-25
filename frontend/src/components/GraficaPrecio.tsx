/** Gráfica de precio de Bitcoin, construida sobre `lightweight-charts`
 * (TradingView).
 *
 * Se usa una librería madura en vez de un SVG propio porque resuelve de forma
 * estable lo que una implementación manual repetidamente deformaba: escalado
 * automático con márgenes, eje temporal real, redimensionado, nitidez en
 * pantallas de alta densidad (dibuja en canvas respetando `devicePixelRatio`)
 * y crosshair para el tooltip.
 *
 * La serie que recibe ya viene agrupada y acotada por `utils/grafico.ts`: aquí
 * no se filtra, ordena ni inventa ningún dato, solo se dibuja. La altura es
 * fija por CSS (`.grafica__lienzo`), así que la gráfica nunca crece con la
 * cantidad de puntos.
 */

import {
  AreaSeries,
  ColorType,
  CrosshairMode,
  LineStyle,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

import { TEXTOS } from "../content/textos";
import { formatearHora, formatearPrecio } from "../utils/formato";
import type { PuntoSerie } from "../utils/grafico";

interface GraficaPrecioProps {
  puntos: PuntoSerie[];
  cargando?: boolean;
  error?: boolean;
  /** `true` cuando el último precio es mayor que el primero de la ventana:
   * solo cambia el color de la línea, no es ninguna señal. */
  subiendo: boolean;
}

interface PuntoResaltado {
  precio: number;
  tiempoMs: number;
}

const COLOR_SUBE = "#22c77e";
const COLOR_BAJA = "#f2555a";

function colores(subiendo: boolean) {
  const linea = subiendo ? COLOR_SUBE : COLOR_BAJA;
  return {
    lineColor: linea,
    // Degradado muy sutil: apenas insinúa el área bajo la línea.
    topColor: `${linea}26`,
    bottomColor: `${linea}00`,
  };
}

/** Hora local de la marca del eje temporal. Sin esto la librería rotula el
 * eje en UTC, que no coincidiría con el resto de horas de la interfaz. */
function etiquetaEje(tiempo: UTCTimestamp): string {
  return new Date((tiempo as number) * 1000).toLocaleTimeString("es", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function GraficaPrecio({ puntos, cargando, error, subiendo }: GraficaPrecioProps) {
  const contenedorRef = useRef<HTMLDivElement>(null);
  const graficaRef = useRef<IChartApi | null>(null);
  const serieRef = useRef<ISeriesApi<"Area"> | null>(null);
  const [resaltado, setResaltado] = useState<PuntoResaltado | null>(null);

  const hayDatos = puntos.length >= 2;

  // Creación de la gráfica: una sola vez. Los datos y el color se actualizan
  // en efectos aparte para no destruir y recrear el canvas en cada tick.
  useEffect(() => {
    const contenedor = contenedorRef.current;
    if (!contenedor) {
      return;
    }

    // Tamaño explícito desde el primer fotograma. `autoSize` delega el
    // dimensionado en un `ResizeObserver`, y hasta que ese observador
    // dispara el canvas conserva su tamaño por defecto (300x150) estirado
    // por CSS: exactamente el aspecto pixelado que hay que evitar. Medir el
    // contenedor aquí garantiza un lienzo nítido desde el inicio, y el
    // observador de más abajo solo se ocupa de los cambios posteriores.
    const rect = contenedor.getBoundingClientRect();

    const grafica = createChart(contenedor, {
      width: Math.max(1, Math.floor(rect.width)),
      height: Math.max(1, Math.floor(rect.height)),
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#6f7d95",
        fontFamily: "Inter, system-ui, sans-serif",
        fontSize: 11,
        attributionLogo: false,
      },
      grid: {
        vertLines: { visible: false },
        horzLines: { color: "#1a2233", style: LineStyle.Solid },
      },
      rightPriceScale: {
        borderVisible: false,
        // Margen arriba y abajo para que los movimientos pequeños se aprecien
        // sin que la línea toque los bordes de la tarjeta.
        scaleMargins: { top: 0.18, bottom: 0.14 },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: false,
        tickMarkFormatter: etiquetaEje,
      },
      crosshair: {
        mode: CrosshairMode.Magnet,
        vertLine: { color: "#2f3a51", width: 1, style: LineStyle.Dashed, labelVisible: false },
        horzLine: { color: "#2f3a51", width: 1, style: LineStyle.Dashed, labelVisible: false },
      },
      // Es una gráfica de seguimiento en vivo, no un terminal navegable:
      // desplazarla o hacer zoom rompería la ventana móvil de 15 minutos.
      handleScroll: false,
      handleScale: false,
    });

    const serie = grafica.addSeries(AreaSeries, {
      ...colores(true),
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerRadius: 4,
    });

    grafica.subscribeCrosshairMove((parametros) => {
      const dato = parametros.seriesData.get(serie);
      if (!dato || parametros.time === undefined) {
        setResaltado(null);
        return;
      }
      const valor = (dato as { value?: number }).value;
      if (valor === undefined) {
        setResaltado(null);
        return;
      }
      setResaltado({ precio: valor, tiempoMs: (parametros.time as number) * 1000 });
    });

    graficaRef.current = grafica;
    serieRef.current = serie;

    // El contenedor puede medir 0 en el primer fotograma (por ejemplo si la
    // tarjeta todavía se está montando); se reintenta una vez ya con el
    // diseño resuelto.
    const reintento = window.requestAnimationFrame(() => {
      const actual = contenedor.getBoundingClientRect();
      if (actual.width > 0 && actual.height > 0) {
        grafica.resize(Math.floor(actual.width), Math.floor(actual.height));
      }
    });

    const ajustarAlContenedor = () => {
      const actual = contenedor.getBoundingClientRect();
      if (actual.width > 0 && actual.height > 0) {
        grafica.resize(Math.floor(actual.width), Math.floor(actual.height));
      }
    };

    let observador: ResizeObserver | undefined;
    if (typeof ResizeObserver !== "undefined") {
      observador = new ResizeObserver(ajustarAlContenedor);
      observador.observe(contenedor);
    }

    // Respaldo: el observador es la vía principal, pero no está garantizado
    // en todos los entornos (algunos navegadores lo suspenden mientras la
    // pestaña no es visible). Escuchar `resize` asegura que la gráfica
    // vuelva a ajustarse al recuperar el foco en vez de quedarse con un
    // tamaño obsoleto.
    window.addEventListener("resize", ajustarAlContenedor);

    return () => {
      window.cancelAnimationFrame(reintento);
      window.removeEventListener("resize", ajustarAlContenedor);
      observador?.disconnect();
      grafica.remove();
      graficaRef.current = null;
      serieRef.current = null;
    };
  }, []);

  // Datos: `setData` completo en cada cambio. Con un máximo de ~320 puntos es
  // barato y evita cualquier problema de orden o duplicados que sí tendría un
  // `update` incremental. `fitContent` mantiene visible toda la ventana, así
  // que el extremo derecho avanza con el tiempo real.
  useEffect(() => {
    const serie = serieRef.current;
    if (!serie) {
      return;
    }
    serie.setData(puntos.map((p) => ({ time: p.tiempo as UTCTimestamp, value: p.valor })));
    graficaRef.current?.timeScale().fitContent();
  }, [puntos]);

  useEffect(() => {
    serieRef.current?.applyOptions(colores(subiendo));
  }, [subiendo]);

  if (error) {
    return (
      <div className="grafica__lienzo">
        <div className="grafica__vacio" role="status">
          <p>{TEXTOS.graficaError}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="grafica__lienzo">
      {/* El contenedor del canvas existe siempre para que la librería pueda
          medirlo; los estados vacíos se superponen encima. */}
      <div ref={contenedorRef} style={{ width: "100%", height: "100%" }} />

      {!hayDatos && (
        <div className="grafica__vacio" role="status" style={{ position: "absolute", inset: 0 }}>
          {cargando && <span className="girador" aria-hidden="true" />}
          <p>{cargando ? TEXTOS.graficaCargando : TEXTOS.graficaSinDatos}</p>
        </div>
      )}

      {hayDatos && resaltado && (
        <div className="grafica__tooltip">
          <strong>{formatearPrecio(resaltado.precio)}</strong>
          <span>{formatearHora(resaltado.tiempoMs)}</span>
        </div>
      )}
    </div>
  );
}
