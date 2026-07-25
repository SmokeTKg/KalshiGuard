/** Tarjeta principal: qué decidió el sistema y con cuánta confianza.
 *
 * Deliberadamente breve. Todo lo secundario (identificador y título original
 * del mercado, motor activo, estado del aprendizaje, motivos completos,
 * ventaja, intervalo, estado de las fuentes) vive en "Ver detalles": la
 * pantalla principal solo responde "¿opero o no, y con cuánta confianza?".
 */

import { IconFlecha, IconReloj } from "./icons";
import { InsigniaDecision, Tarjeta, estiloTono } from "./ui";
import { TEXTOS } from "../content/textos";
import type { DecisionPresentacion } from "../types/presentacion";
import { tonoDecision } from "../utils/decision";
import { formatearHora, formatearPorcentaje } from "../utils/formato";

interface TarjetaDecisionProps {
  decision: DecisionPresentacion;
  proximaEvaluacion: string | null;
  onVerDetalles: () => void;
}

export function TarjetaDecision({
  decision,
  proximaEvaluacion,
  onVerDetalles,
}: TarjetaDecisionProps) {
  const { resultado, probabilidad } = decision;

  // Se prefiere la probabilidad del motor; si no existe, la implícita del
  // mercado. Si tampoco, "No disponible" — nunca un 0 % o 50 % de relleno.
  const confianza = probabilidad?.estimada_porcentaje ?? probabilidad?.mercado_porcentaje ?? null;
  const esDelMercado =
    probabilidad?.estimada_porcentaje === null || probabilidad?.estimada_porcentaje === undefined;

  return (
    <Tarjeta className="decision" tituloId="titulo-decision">
      <div style={estiloTono(tonoDecision(resultado.codigo))}>
        <div className="decision__cabecera">
          <div>
            <p className="decision__activo">{TEXTOS.activo}</p>
            <h1 className="decision__titulo" id="titulo-decision">
              {TEXTOS.tituloDecision}
            </h1>
          </div>
          <span className="decision__tiempos">
            <span>
              <IconReloj />
              {TEXTOS.ultimaEvaluacion}: <strong>{formatearHora(decision.actualizado_en)}</strong>
            </span>
            {proximaEvaluacion && (
              <span>
                {TEXTOS.proximaEvaluacion}: <strong className="numero">{proximaEvaluacion}</strong>
              </span>
            )}
          </span>
        </div>

        <div className="decision__veredicto">
          <InsigniaDecision codigo={resultado.codigo} grande />
          <span className="decision__confianza">
            <span className="decision__confianza-valor">{formatearPorcentaje(confianza)}</span>
            <span className="decision__confianza-etiqueta">
              {esDelMercado ? TEXTOS.probabilidadMercado : TEXTOS.confianza}
            </span>
          </span>
          <button type="button" className="boton decision__accion" onClick={onVerDetalles}>
            {TEXTOS.verDetalles}
            <IconFlecha />
          </button>
        </div>

        <p className="decision__resumen">{resultado.resumen}</p>
      </div>
    </Tarjeta>
  );
}
