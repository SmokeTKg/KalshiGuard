/** Fila de tres tarjetas del mismo ancho: confianza, riesgo y calidad de
 * datos. Responden "¿cuánta confianza hay?", "¿cuánto riesgo?" y "¿los datos
 * sirven?" sin repetir nada del resumen del mercado.
 *
 * La ventaja se integra dentro de la tarjeta de confianza (con su unidad y su
 * dirección explicadas) en vez de ocupar una tarjeta aislada con un número
 * suelto que nadie puede interpretar. */

import { IconAlerta, IconBase, IconMedidor } from "./icons";
import { Barra, Insignia, Tarjeta } from "./ui";
import { TEXTOS } from "../content/textos";
import type { DecisionPresentacion } from "../types/presentacion";
import { tonoNivel } from "../utils/decision";
import { formatearPorcentaje } from "../utils/formato";

export function TarjetasEvaluacion({ decision }: { decision: DecisionPresentacion }) {
  const { probabilidad, ventaja, riesgo, calidad_datos: calidad } = decision;
  const estimada = probabilidad?.estimada_porcentaje ?? null;
  const mercado = probabilidad?.mercado_porcentaje ?? null;

  return (
    <div className="evaluacion">
      <Tarjeta titulo={TEXTOS.confianza} icono={<IconMedidor />} tituloId="titulo-confianza">
        {estimada === null ? (
          <p className="evaluacion__valor evaluacion__valor--apagado">{TEXTOS.noDisponible}</p>
        ) : (
          <>
            <p className="evaluacion__valor">{formatearPorcentaje(estimada)}</p>
            <Barra porcentaje={estimada} />
          </>
        )}

        <div className="evaluacion__detalle">
          {probabilidad?.intervalo_texto && (
            <Insignia tono="neutral">
              {TEXTOS.intervaloEstimado}: {probabilidad.intervalo_texto}
            </Insignia>
          )}
          {mercado !== null && (
            <Insignia tono="neutral">
              {TEXTOS.probabilidadMercado}: {formatearPorcentaje(mercado)}
            </Insignia>
          )}
        </div>

        {ventaja && (
          <p className="evaluacion__nota">
            {TEXTOS.ventaja}: {ventaja.puntos} {TEXTOS.ventajaPuntos}{" "}
            {ventaja.puntos >= 0 ? TEXTOS.ventajaFavorable : TEXTOS.ventajaDesfavorable}.
          </p>
        )}
      </Tarjeta>

      <Tarjeta titulo={TEXTOS.riesgo} icono={<IconAlerta />} tituloId="titulo-riesgo">
        <p className="evaluacion__nivel">
          <Insignia tono={tonoNivel(riesgo.nivel)}>{riesgo.nivel}</Insignia>
        </p>
        <p className="evaluacion__nota">{riesgo.texto}</p>
      </Tarjeta>

      <Tarjeta titulo={TEXTOS.calidadDatos} icono={<IconBase />} tituloId="titulo-calidad">
        <p className="evaluacion__nivel">
          <Insignia tono={tonoNivel(calidad.nivel)}>{calidad.nivel}</Insignia>
        </p>
        <p className="evaluacion__nota">{calidad.texto}</p>
      </Tarjeta>
    </div>
  );
}
