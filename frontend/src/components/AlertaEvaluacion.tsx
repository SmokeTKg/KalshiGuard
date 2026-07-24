/** Aviso visual de una evaluación nueva (sección 2 de la especificación de
 * alertas): aparece para cualquier evaluación nueva detectada (operable o
 * no — cada código tiene su propio color, ver `EstadoBadge`), se cierra sola
 * después de un tiempo generoso para poder leerla, y también se puede
 * cerrar a mano. Es un aviso superpuesto (`position: fixed`), nunca oculta
 * de forma permanente la tarjeta principal ni cambia el layout del resto de
 * la página. */

import { useEffect } from "react";

import { EstadoBadge } from "./EstadoBadge";
import { nivelTono } from "./NivelBadge";
import { IconClock, IconGauge, IconX } from "./icons";
import { TEXTOS } from "../content/textos";
import type { DecisionPresentacion } from "../types/presentacion";

const DURACION_AUTOCIERRE_MS = 16_000;

interface AlertaEvaluacionProps {
  decision: DecisionPresentacion;
  onCerrar: () => void;
}

export function AlertaEvaluacion({ decision, onCerrar }: AlertaEvaluacionProps) {
  useEffect(() => {
    const id = window.setTimeout(onCerrar, DURACION_AUTOCIERRE_MS);
    return () => window.clearTimeout(id);
  }, [onCerrar]);

  const probabilidad =
    decision.probabilidad?.estimada_porcentaje ?? decision.probabilidad?.mercado_porcentaje ?? null;

  return (
    <div className="alerta-evaluacion" role="alert">
      <p className="alerta-evaluacion__eyebrow">{TEXTOS.nuevaEvaluacionEtiqueta}</p>

      <div className="alerta-evaluacion__cuerpo">
        <EstadoBadge codigo={decision.resultado.codigo} tamano="lg" />

        <div className="alerta-evaluacion__detalle">
          <p className="alerta-evaluacion__referencia">
            {TEXTOS.tituloAnalisisEtiqueta} · {decision.mercado.id}
          </p>
          <p className="alerta-evaluacion__resumen">{decision.resultado.resumen}</p>
          <div className="alerta-evaluacion__meta">
            <span className="alerta-evaluacion__meta-item">
              <IconClock />
              {new Date(decision.actualizado_en).toLocaleTimeString("es")}
            </span>
            {probabilidad !== null && (
              <span className="alerta-evaluacion__meta-item">
                <IconGauge />
                {TEXTOS.probabilidadResumenEtiqueta}: {probabilidad} %
              </span>
            )}
            <span className={`badge badge--${nivelTono(decision.calidad_datos.nivel)}`}>
              {TEXTOS.tituloCalidadPrefijo}: {decision.calidad_datos.nivel}
            </span>
          </div>
        </div>

        <button
          type="button"
          className="alerta-evaluacion__cerrar"
          onClick={onCerrar}
          aria-label={TEXTOS.cerrarAlertaEtiqueta}
        >
          <IconX />
        </button>
      </div>
    </div>
  );
}
