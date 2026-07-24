import type { CSSProperties } from "react";
import { useState } from "react";

import { Card } from "../components/Card";
import { ContadorEvaluacion } from "../components/ContadorEvaluacion";
import { EstadoBadge, estadoVisual } from "../components/EstadoBadge";
import { nivelTono } from "../components/NivelBadge";
import { ProbabilityBar } from "../components/ProbabilityBar";
import {
  IconAlertOctagon,
  IconChevronDown,
  IconClock,
  IconDatabase,
  IconGauge,
  IconLayers,
  IconSlashCircle,
  IconWifi,
  IconWifiOff,
} from "../components/icons";
import { TEXTOS } from "../content/textos";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";

const TONO_A_ICONO_ESTADO = {
  success: "status-item__icon--ok",
  danger: "status-item__icon--off",
  warning: "status-item__icon--off",
  info: "status-item__icon--off",
  neutral: "status-item__icon--off",
} as const;

export function PaginaPrincipal() {
  const { data: estado } = useEstadoSistema();
  const { data: decision, isLoading, isError } = useDecisionPresentation();
  const [mostrarRazones, setMostrarRazones] = useState(false);

  const visualResultado = decision?.mercado ? estadoVisual(decision.resultado.codigo) : null;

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
            <article
              className="decision-card"
              style={{ "--accent": `var(--color-${visualResultado.tono})` } as CSSProperties}
              aria-labelledby="pregunta-mercado"
            >
              <p className="decision-card__market">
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
                  <IconClock />
                  {TEXTOS.ultimaEvaluacion}: {new Date(decision.actualizado_en).toLocaleTimeString("es")}
                </span>
              </p>

              <h2 id="pregunta-mercado" className="decision-card__question">
                {decision.mercado.pregunta}
              </h2>

              <div className="decision-card__badge-row">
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

              <p className="decision-card__summary">{decision.resultado.resumen}</p>

              {decision.resultado.lado_favorecido && (
                <p className="decision-card__favored">
                  <strong>
                    {TEXTOS.favoreceEnEsteMercado}: {decision.resultado.lado_favorecido}
                  </strong>
                </p>
              )}

              {decision.razones.length > 0 && (
                <div className="decision-card__reasons">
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
                      {decision.razones.map((razon) => (
                        <li key={razon}>{razon}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <p className="risk-notice">{decision.aviso}</p>
            </article>

            <div className="card-grid card-grid--3">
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
            </div>
          </>
        )}
      </section>

      <Card eyebrow={TEXTOS.proximaEvaluacion} icon={<IconClock />}>
        <ContadorEvaluacion
          minutos={estado?.evaluacion_minutos}
          ultimaEvaluacion={decision?.actualizado_en ?? null}
        />
        <p className="metrics-note">{TEXTOS.evaluacionExplicacion}</p>
      </Card>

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
            <div className="status-item">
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
