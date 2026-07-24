import type { CSSProperties } from "react";
import { useMemo, useState } from "react";

import { Card } from "../components/Card";
import { EstadoBadge, estadoVisual } from "../components/EstadoBadge";
import { MiniChart } from "../components/MiniChart";
import { nivelTono } from "../components/NivelBadge";
import { ProbabilityBar } from "../components/ProbabilityBar";
import {
  IconAlertOctagon,
  IconChevronDown,
  IconClock,
  IconDatabase,
  IconGauge,
  IconHistoryClock,
  IconLayers,
  IconSlashCircle,
  IconTrendDown,
  IconTrendUp,
  IconWifi,
  IconWifiOff,
} from "../components/icons";
import { TEXTOS } from "../content/textos";
import { useBinanceTickerVivo } from "../hooks/useBinanceTickerVivo";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";
import { useResumenBitcoin } from "../hooks/useResumenBitcoin";
import { useResumenKalshi } from "../hooks/useResumenKalshi";
import type { ResumenKalshi } from "../types/kalshi";
import type { PuntoPrecio } from "../types/bitcoin";
import { formatearRestante, proximaEvaluacion } from "../utils/evaluacion";
import { prepararSeriePrecio } from "../utils/grafico";

const TONO_A_ICONO_ESTADO = {
  success: "status-item__icon--ok",
  danger: "status-item__icon--off",
  warning: "status-item__icon--off",
  info: "status-item__icon--off",
  neutral: "status-item__icon--off",
} as const;

function formatearPrecio(valor: number | null): string {
  if (valor === null) {
    return TEXTOS.noDisponible;
  }
  return valor.toLocaleString("es", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

function formatearVariacion(valor: number | null): string {
  if (valor === null) {
    return TEXTOS.noDisponible;
  }
  const signo = valor > 0 ? "+" : "";
  return `${signo}${valor} %`;
}

function formatearHoraActualizacion(valor: number | string | null): string {
  if (valor === null) {
    return TEXTOS.noDisponible;
  }
  return new Date(valor).toLocaleTimeString("es");
}

function formatearTiempoRestante(segundos: number | null | undefined): string {
  if (segundos === null || segundos === undefined || segundos <= 0) {
    return TEXTOS.noDisponible;
  }
  const horas = Math.floor(segundos / 3600);
  const minutos = Math.floor((segundos % 3600) / 60);
  if (horas > 0) {
    return `${horas} h ${minutos} min`;
  }
  return `${minutos} min`;
}

function formatearPrecioKalshi(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  return valor.toLocaleString("es", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatearNumero(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) {
    return TEXTOS.noDisponible;
  }
  return valor.toLocaleString("es", { maximumFractionDigits: 0 });
}

function esCeroONulo(valor: number | null | undefined): boolean {
  return valor === null || valor === undefined || valor === 0;
}

/** Si el mercado no tiene volumen ni liquidez reales todavía, los campos de
 * precio son solo el residuo mecánico de un mercado sin operar (p. ej. YES
 * en 0 y NO en 1 por complementariedad) — no aportan información útil para
 * decidir. En ese caso se muestra un aviso honesto en vez de una tabla llena
 * de ceros. */
function kalshiSinActividad(resumen: ResumenKalshi | undefined): boolean {
  if (!resumen?.disponible) {
    return true;
  }
  return esCeroONulo(resumen.volumen) && esCeroONulo(resumen.liquidez);
}

export function PaginaPrincipal() {
  const { data: estado } = useEstadoSistema();
  const { data: decision, isLoading, isError } = useDecisionPresentation();
  const { data: resumen, isLoading: resumenCargando, isError: resumenError } = useResumenBitcoin();
  const { data: kalshiResumen } = useResumenKalshi(decision?.mercado?.id);
  const ticker = useBinanceTickerVivo();
  const [mostrarRazones, setMostrarRazones] = useState(false);

  const visualResultado = decision?.mercado ? estadoVisual(decision.resultado.codigo) : null;

  const puntosGrafico = useMemo<PuntoPrecio[]>(() => {
    const historicos = resumen?.serie_precios ?? [];
    const combinados = ticker.historialVivo.length === 0 ? historicos : [...historicos, ...ticker.historialVivo];
    return prepararSeriePrecio(combinados, Date.now());
  }, [resumen, ticker.historialVivo]);

  const ultimoPunto = puntosGrafico[puntosGrafico.length - 1] ?? null;

  // El precio y el cambio de 24h se toman del stream en vivo de Binance
  // cuando está conectado; si todavía no abrió o se cortó, se cae de forma
  // honesta al último valor real que ya tenía el backend (`GET /bitcoin/resumen`),
  // nunca a un dato inventado. Cuando la gráfica ya tiene datos, el precio
  // mostrado es siempre su último punto real, para que ambos coincidan.
  const precioActual = ultimoPunto
    ? ultimoPunto.precio
    : ticker.conectado
      ? ticker.precio
      : (resumen?.precio_actual ?? ticker.precio);
  const variacion = ticker.conectado
    ? ticker.variacion24h
    : (resumen?.variacion_24h_porcentaje ?? ticker.variacion24h);
  const ultimaActualizacionPrecio = ultimoPunto
    ? new Date(ultimoPunto.tiempo).getTime()
    : ticker.conectado
      ? ticker.actualizadoEn
      : (resumen?.actualizado_en ?? null);

  // "En vivo" solo cuando el stream realmente está entregando datos ahora
  // mismo; si llegó a estarlo y se cortó, se informa explícitamente en vez
  // de solo apagar en silencio la etiqueta "En vivo".
  const estadoConexionPrecio = ticker.conectado
    ? "conectado"
    : ticker.conectadoAlgunaVez
      ? "interrumpido"
      : precioActual !== null
        ? "respaldo"
        : "sin-datos";

  const proxima = estado?.evaluacion_minutos
    ? formatearRestante(proximaEvaluacion(estado.evaluacion_minutos, new Date()).getTime() - Date.now())
    : TEXTOS.noDisponible;

  const sinActividadKalshi = kalshiSinActividad(kalshiResumen);

  return (
    <main className="page">
      <h1 className="sr-only">{TEXTOS.nombreApp}</h1>
      <p className="page-eyebrow sr-only">{TEXTOS.subtitulo}</p>

      <section aria-live="polite" className="page-section">
        {isLoading && (
          <Card>
            <div className="loading-row">
              <span className="spinner" aria-hidden="true" />
              <p>{TEXTOS.cargandoMercado}</p>
            </div>
          </Card>
        )}

        {isError && (
          <div className="state-banner state-banner--danger" role="alert">
            <IconAlertOctagon />
            <p>{TEXTOS.sinConexionBackend}</p>
          </div>
        )}

        {!isLoading && !isError && !decision?.mercado && (
          <Card>
            <div className="empty-state">
              <IconSlashCircle />
              <p className="empty-state__title">{TEXTOS.sinMercadosCompatibles}</p>
              <p className="empty-state__body">{TEXTOS.explicacionSinMercados}</p>
            </div>
          </Card>
        )}

        {decision?.mercado && visualResultado && (
          <>
            {/* 1. Decisión actual: tarjeta compacta, sin precio ni gráfica. */}
            <article
              className="hero-card"
              style={{ "--accent": `var(--color-${visualResultado.tono})` } as CSSProperties}
              aria-labelledby="pregunta-mercado"
            >
              <div className="hero-card__meta">
                <span className="pill-outline">
                  <IconClock />
                  {TEXTOS.estadoMercadoEtiqueta}: {decision.mercado.estado}
                  {decision.mercado.cierre && (
                    <>
                      {" "}
                      — {TEXTOS.cierreMercadoEtiqueta}:{" "}
                      {new Date(decision.mercado.cierre).toLocaleString("es")}
                    </>
                  )}
                </span>
                <span className="pill-outline">
                  <IconHistoryClock />
                  {TEXTOS.ultimaEvaluacion}: {new Date(decision.actualizado_en).toLocaleTimeString("es")}
                </span>
              </div>

              <p className="hero-card__eyebrow">{TEXTOS.tituloAnalisisEtiqueta}</p>
              <h2 id="pregunta-mercado" className="hero-card__question">
                {TEXTOS.tituloAnalisisDescripcion}
              </h2>

              <div className="hero-card__decision">
                <EstadoBadge codigo={decision.resultado.codigo} tamano="lg" />
                {decision.probabilidad?.estimada_porcentaje !== null &&
                  decision.probabilidad?.estimada_porcentaje !== undefined && (
                    <span className="pill-outline pill-outline--accent">
                      <IconGauge />
                      {TEXTOS.probabilidadResumenEtiqueta}: {decision.probabilidad.estimada_porcentaje} %
                    </span>
                  )}
                {(decision.probabilidad?.estimada_porcentaje === null ||
                  decision.probabilidad?.estimada_porcentaje === undefined) &&
                  decision.probabilidad?.mercado_porcentaje !== null &&
                  decision.probabilidad?.mercado_porcentaje !== undefined && (
                    <span className="pill-outline pill-outline--accent">
                      <IconGauge />
                      {TEXTOS.probabilidadResumenEtiqueta}: {decision.probabilidad.mercado_porcentaje} %
                    </span>
                  )}
              </div>

              <p className="hero-card__summary">{decision.resultado.resumen}</p>

              {decision.resultado.lado_favorecido && (
                <p className="hero-card__favored">
                  <strong>
                    {TEXTOS.favoreceEnEsteMercado}: {decision.resultado.lado_favorecido}
                  </strong>
                </p>
              )}

              {decision.razones.length > 0 && (
                <div className="hero-card__reasons">
                  <button
                    type="button"
                    className="reasons-toggle"
                    aria-expanded={mostrarRazones}
                    onClick={() => setMostrarRazones((valor) => !valor)}
                  >
                    {TEXTOS.verPorQue}
                    <IconChevronDown />
                  </button>
                  {mostrarRazones && (
                    <ul className="reasons-list">
                      <li>
                        {TEXTOS.filtroMercadoEtiqueta}: {decision.mercado.id}
                      </li>
                      {decision.razones.map((razon) => (
                        <li key={razon}>{razon}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <p className="risk-notice">{decision.aviso}</p>
            </article>

            {/* 2-3. Precio y gráfica en tiempo real, junto al resumen del mercado. */}
            <div className="market-layout">
              <Card
                className="market-layout__chart"
                eyebrow={TEXTOS.graficoPrecioTitulo}
                ariaLabelledBy="grafico-titulo"
              >
                <MiniChart
                  puntos={puntosGrafico}
                  cargando={resumenCargando && puntosGrafico.length === 0}
                  error={resumenError && puntosGrafico.length === 0}
                />
              </Card>

              <Card
                className="market-layout__panel"
                eyebrow={TEXTOS.panelMercadoEtiqueta}
                ariaLabelledBy="panel-mercado-titulo"
              >
                <div className="stat-tile-grid">
                  <div className="stat-tile">
                    <span className="stat-tile__label">
                      {TEXTOS.precioActualEtiqueta}
                      {estadoConexionPrecio === "conectado" && (
                        <span className="live-tag" title={TEXTOS.enVivoEtiqueta}>
                          <span className="live-tag__dot" aria-hidden="true" />
                          {TEXTOS.enVivoEtiqueta}
                        </span>
                      )}
                      {estadoConexionPrecio === "interrumpido" && (
                        <span className="live-tag live-tag--alerta" title={TEXTOS.conexionInterrumpidaEtiqueta}>
                          {TEXTOS.conexionInterrumpidaEtiqueta}
                        </span>
                      )}
                      {estadoConexionPrecio === "sin-datos" && (
                        <span className="live-tag live-tag--alerta" title={TEXTOS.datosNoDisponiblesEtiqueta}>
                          {TEXTOS.datosNoDisponiblesEtiqueta}
                        </span>
                      )}
                    </span>
                    <span className="stat-tile__value">{formatearPrecio(precioActual)}</span>
                  </div>

                  <div className="stat-tile">
                    <span className="stat-tile__label">
                      {variacion !== null && variacion >= 0 ? <IconTrendUp /> : <IconTrendDown />}
                      {TEXTOS.cambio24hEtiqueta}
                    </span>
                    <span
                      className={`stat-tile__value ${variacion !== null ? (variacion >= 0 ? "stat-tile__value--success" : "stat-tile__value--danger") : ""}`}
                    >
                      {formatearVariacion(variacion)}
                    </span>
                  </div>

                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.actualizadoEtiqueta}</span>
                    <span className="stat-tile__value">{formatearHoraActualizacion(ultimaActualizacionPrecio)}</span>
                  </div>

                  <div className="stat-tile">
                    <span className="stat-tile__label">
                      <IconHistoryClock />
                      {TEXTOS.proximaEvaluacion}
                    </span>
                    <span className="stat-tile__value">{proxima}</span>
                  </div>

                  <div className="stat-tile">
                    <span className="stat-tile__label">
                      <IconClock />
                      {TEXTOS.tiempoRestanteEtiqueta}
                    </span>
                    <span className="stat-tile__value">
                      {formatearTiempoRestante(decision.mercado.tiempo_restante_segundos)}
                    </span>
                  </div>

                  <div className="stat-tile">
                    <span className="stat-tile__label">
                      {estado?.binance_conectado ? <IconWifi /> : <IconWifiOff />}
                      {TEXTOS.binanceConectado}
                    </span>
                    <span className="stat-tile__value">{estado?.binance_conectado ? "Sí" : "No"}</span>
                  </div>

                  <div className="stat-tile">
                    <span className="stat-tile__label">
                      {estado?.kalshi_conectado ? <IconWifi /> : <IconWifiOff />}
                      {TEXTOS.kalshiConectado}
                    </span>
                    <span className="stat-tile__value">{estado?.kalshi_conectado ? "Sí" : "No"}</span>
                  </div>
                </div>
              </Card>
            </div>

            {/* 4. Probabilidad, riesgo y calidad: una fila equilibrada. */}
            <div className="card-grid card-grid--metrics">
              {decision.probabilidad && (
                <Card
                  eyebrow={TEXTOS.tituloProbabilidad}
                  icon={<IconGauge />}
                  ariaLabelledBy="probabilidad-titulo"
                >
                  {decision.probabilidad.estimada_porcentaje !== null && (
                    <div className="metric-block">
                      <p className="metric-label">
                        {TEXTOS.probabilidadEstimadaEtiqueta}: {decision.probabilidad.estimada_porcentaje} %
                      </p>
                      <ProbabilityBar porcentaje={decision.probabilidad.estimada_porcentaje} />
                    </div>
                  )}
                  {decision.probabilidad.mercado_porcentaje !== null && (
                    <div className="metric-block">
                      <p className="metric-label">
                        {TEXTOS.probabilidadMercadoEtiqueta}: {decision.probabilidad.mercado_porcentaje} %
                      </p>
                      <ProbabilityBar
                        porcentaje={decision.probabilidad.mercado_porcentaje}
                        color="neutral"
                      />
                    </div>
                  )}
                  {decision.probabilidad.estimada_porcentaje !== null &&
                    decision.probabilidad.mercado_porcentaje !== null && (
                      <div className="prob-legend">
                        <span className="prob-legend__item">
                          <span
                            className="prob-legend__dot"
                            style={{ "--dot": "var(--color-primary)" } as CSSProperties}
                          />
                          {TEXTOS.probabilidadEstimadaEtiqueta}
                        </span>
                        <span className="prob-legend__item">
                          <span
                            className="prob-legend__dot"
                            style={{ "--dot": "var(--color-text-faint)" } as CSSProperties}
                          />
                          {TEXTOS.probabilidadMercadoEtiqueta}
                        </span>
                      </div>
                    )}
                  {decision.probabilidad.intervalo_texto && (
                    <p className="metric-label" style={{ marginTop: 10 }}>
                      {TEXTOS.intervaloEstimadoEtiqueta}: {decision.probabilidad.intervalo_texto}
                    </p>
                  )}
                </Card>
              )}

              <Card ariaLabelledBy="riesgo-titulo">
                <h3
                  id="riesgo-titulo"
                  className={`badge badge--heading badge--${nivelTono(decision.riesgo.nivel)}`}
                >
                  {TEXTOS.tituloRiesgoPrefijo}: {decision.riesgo.nivel}
                </h3>
                <p className="card-body-text">{decision.riesgo.texto}</p>
              </Card>

              <Card ariaLabelledBy="calidad-titulo">
                <h3
                  id="calidad-titulo"
                  className={`badge badge--heading badge--${nivelTono(decision.calidad_datos.nivel)}`}
                >
                  {TEXTOS.tituloCalidadPrefijo}: {decision.calidad_datos.nivel}
                </h3>
                <p className="card-body-text">{decision.calidad_datos.texto}</p>
              </Card>

              {decision.ventaja && (
                <Card eyebrow={TEXTOS.tituloVentaja} icon={<IconLayers />} ariaLabelledBy="ventaja-titulo">
                  <div className="stat-block">
                    <span className="stat-block__value">{decision.ventaja.puntos}</span>
                    <span className="stat-block__label">
                      <strong>{decision.ventaja.texto}</strong>
                    </span>
                  </div>
                </Card>
              )}
            </div>

            {/* 5. Datos de Kalshi: solo si aportan información real. */}
            <Card eyebrow={TEXTOS.tituloDatosKalshi} icon={<IconLayers />} ariaLabelledBy="kalshi-titulo">
              {sinActividadKalshi ? (
                <p className="card-body-text">
                  {TEXTOS.kalshiSinDatos}
                  {kalshiResumen?.actualizado_en && (
                    <>
                      {" "}
                      {TEXTOS.actualizadoEtiqueta}: {formatearHoraActualizacion(kalshiResumen.actualizado_en)}
                    </>
                  )}
                </p>
              ) : (
                <div className="kalshi-grid">
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiPrecioYesEtiqueta}</span>
                    <span className="stat-tile__value">{formatearPrecioKalshi(kalshiResumen?.precio_yes)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiPrecioNoEtiqueta}</span>
                    <span className="stat-tile__value">{formatearPrecioKalshi(kalshiResumen?.precio_no)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiMejorCompraEtiqueta}</span>
                    <span className="stat-tile__value">{formatearPrecioKalshi(kalshiResumen?.mejor_compra)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiMejorVentaEtiqueta}</span>
                    <span className="stat-tile__value">{formatearPrecioKalshi(kalshiResumen?.mejor_venta)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiDiferencialEtiqueta}</span>
                    <span className="stat-tile__value">{formatearPrecioKalshi(kalshiResumen?.diferencial)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiVolumenEtiqueta}</span>
                    <span className="stat-tile__value">{formatearNumero(kalshiResumen?.volumen)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.kalshiLiquidezEtiqueta}</span>
                    <span className="stat-tile__value">{formatearPrecioKalshi(kalshiResumen?.liquidez)}</span>
                  </div>
                  <div className="stat-tile">
                    <span className="stat-tile__label">{TEXTOS.actualizadoEtiqueta}</span>
                    <span className="stat-tile__value">
                      {formatearHoraActualizacion(kalshiResumen?.actualizado_en ?? null)}
                    </span>
                  </div>
                </div>
              )}
            </Card>
          </>
        )}
      </section>

      {/* 6. Estado del sistema: franja compacta al final. */}
      <Card eyebrow={TEXTOS.estadoSistema} icon={<IconDatabase />} ariaLabelledBy="estado-sistema-titulo">
        <div className="status-grid">
          <div className="status-item">
            <span
              className={`status-item__icon ${estado?.kalshi_conectado ? "status-item__icon--ok" : "status-item__icon--off"}`}
            >
              {estado?.kalshi_conectado ? <IconWifi /> : <IconWifiOff />}
            </span>
            <span className="status-item__text">
              <span className="status-item__label">{TEXTOS.kalshiConectado}</span>
              <span className="status-item__value">{estado?.kalshi_conectado ? "Sí" : "No"}</span>
            </span>
          </div>

          <div className="status-item">
            <span
              className={`status-item__icon ${estado?.binance_conectado ? "status-item__icon--ok" : "status-item__icon--off"}`}
            >
              {estado?.binance_conectado ? <IconWifi /> : <IconWifiOff />}
            </span>
            <span className="status-item__text">
              <span className="status-item__label">{TEXTOS.binanceConectado}</span>
              <span className="status-item__value">{estado?.binance_conectado ? "Sí" : "No"}</span>
            </span>
          </div>

          <div className="status-item">
            <span
              className={`status-item__icon ${estado?.datos_actualizados ? "status-item__icon--ok" : "status-item__icon--off"}`}
            >
              <IconDatabase />
            </span>
            <span className="status-item__text">
              <span className="status-item__label">{TEXTOS.datosActualizados}</span>
              <span className="status-item__value">{estado?.datos_actualizados ? "Sí" : "No"}</span>
            </span>
          </div>

          {estado?.deriva && (
            <div className="status-item status-item--ancho">
              <span
                className={`status-item__icon ${TONO_A_ICONO_ESTADO[nivelDerivaTono(estado.deriva)]}`}
              >
                <IconGauge />
              </span>
              <p className="status-item__text status-item__text--inline">
                {TEXTOS.estadoDeriva}: {estado.deriva}
              </p>
            </div>
          )}
        </div>
      </Card>

      {!decision?.mercado && (
        <footer className="risk-notice">
          <p>{TEXTOS.avisoRiesgo}</p>
        </footer>
      )}
    </main>
  );
}

function nivelDerivaTono(deriva: string): keyof typeof TONO_A_ICONO_ESTADO {
  if (deriva.includes("IMPORTANTE")) return "danger";
  if (deriva.includes("LEVE")) return "warning";
  return "success";
}
