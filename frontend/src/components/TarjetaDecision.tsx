/** Tarjeta principal: qué decidió el sistema en la última evaluación.
 *
 * La decisión es el elemento visual dominante (insignia grande con el color
 * de su estado y una franja lateral del mismo tono). El estado del
 * aprendizaje aparece solo como información secundaria en el pie: nunca
 * sustituye a la decisión, de modo que "VALIDACIÓN EN CURSO" jamás aparece
 * como respuesta operativa mientras el motor inicial sí produjo una.
 */

import { IconCalendario, IconFlecha, IconReloj } from "./icons";
import { InsigniaDecision, Pildora, Tarjeta, estiloTono } from "./ui";
import { TEXTOS } from "../content/textos";
import type { DecisionPresentacion } from "../types/presentacion";
import { tonoDecision } from "../utils/decision";
import { formatearFechaHora, formatearHora, formatearPorcentaje } from "../utils/formato";

interface TarjetaDecisionProps {
  decision: DecisionPresentacion;
  proximaEvaluacion: string | null;
  onVerDetalles: () => void;
}

export function TarjetaDecision({ decision, proximaEvaluacion, onVerDetalles }: TarjetaDecisionProps) {
  const { resultado, mercado, probabilidad } = decision;

  // Se prefiere la probabilidad del modelo/motor; si no existe, la implícita
  // del mercado. Si tampoco, "No disponible" — nunca un 0 % o 50 % de relleno.
  const confianza =
    probabilidad?.estimada_porcentaje ?? probabilidad?.mercado_porcentaje ?? null;
  const esProbabilidadDelMercado =
    probabilidad?.estimada_porcentaje === null || probabilidad?.estimada_porcentaje === undefined;

  return (
    <Tarjeta className="decision" tituloId="titulo-decision">
      <div style={estiloTono(tonoDecision(resultado.codigo))}>
        <div className="decision__meta">
          <Pildora>
            <IconReloj />
            {TEXTOS.estadoMercado}: {mercado.estado}
          </Pildora>
          {mercado.cierre && (
            <Pildora>
              <IconCalendario />
              {TEXTOS.cierre}: {formatearFechaHora(mercado.cierre)}
            </Pildora>
          )}
          <Pildora>
            {TEXTOS.ultimaEvaluacion}: {formatearHora(decision.actualizado_en)}
          </Pildora>
          {proximaEvaluacion && (
            <Pildora>
              {TEXTOS.proximaEvaluacion}: {proximaEvaluacion}
            </Pildora>
          )}
        </div>

        <p className="decision__activo">{TEXTOS.activo}</p>
        <h1 className="decision__pregunta" id="titulo-decision">
          {TEXTOS.tituloDecision}
        </h1>

        <div className="decision__veredicto">
          <InsigniaDecision codigo={resultado.codigo} grande />
          <span className="decision__confianza">
            <span className="decision__confianza-valor">{formatearPorcentaje(confianza)}</span>
            <span className="decision__confianza-etiqueta">
              {esProbabilidadDelMercado ? TEXTOS.probabilidadMercado : TEXTOS.confianza}
            </span>
          </span>
        </div>

        <p className="decision__resumen">{resultado.resumen}</p>

        <div className="decision__pie">
          <span className="decision__origen">
            <span>
              {TEXTOS.motor}: <strong>{decision.motor_origen}</strong>
            </span>
            <span>
              {TEXTOS.aprendizaje}: <strong>{decision.aprendizaje_estado}</strong>
            </span>
          </span>
          <button type="button" className="boton" onClick={onVerDetalles}>
            {TEXTOS.verDetalles}
            <IconFlecha />
          </button>
        </div>
      </div>
    </Tarjeta>
  );
}
