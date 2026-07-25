/** Datos del mercado de Kalshi.
 *
 * Cuando el mercado no tiene volumen ni liquidez reales, sus precios son solo
 * el residuo mecánico de un contrato sin operar (SÍ en 0, NO en 1 por
 * complementariedad): no aportan nada para decidir. En ese caso se muestra un
 * aviso de una línea en vez de una cuadrícula llena de ceros.
 *
 * No repite estado del mercado, hora de cierre ni conexión: eso ya está en el
 * resumen del mercado y en la franja de estado del sistema. */

import { IconCapas } from "./icons";
import { Dato, Tarjeta } from "./ui";
import { TEXTOS } from "../content/textos";
import type { ResumenKalshi } from "../types/kalshi";
import { formatearHora, formatearNumero, formatearPrecioContrato } from "../utils/formato";

function sinValor(valor: number | null | undefined): boolean {
  return valor === null || valor === undefined || valor === 0;
}

/** Sin volumen NI liquidez no hay actividad real que mostrar. */
export function kalshiSinActividad(resumen: ResumenKalshi | undefined): boolean {
  if (!resumen?.disponible) {
    return true;
  }
  return sinValor(resumen.volumen) && sinValor(resumen.liquidez);
}

export function PanelKalshi({ resumen }: { resumen: ResumenKalshi | undefined }) {
  const vacio = kalshiSinActividad(resumen);

  return (
    <Tarjeta titulo={TEXTOS.datosKalshi} icono={<IconCapas />} tituloId="titulo-kalshi">
      {vacio ? (
        <p className="kalshi-vacio">
          {TEXTOS.kalshiSinActividad}
          {resumen?.actualizado_en && (
            <span className="kalshi-vacio__hora">
              {TEXTOS.ultimaActualizacion}: {formatearHora(resumen.actualizado_en)}
            </span>
          )}
        </p>
      ) : (
        <div className="kalshi-grid">
          <Dato etiqueta={TEXTOS.precioSi} valor={formatearPrecioContrato(resumen?.precio_yes)} />
          <Dato etiqueta={TEXTOS.precioNo} valor={formatearPrecioContrato(resumen?.precio_no)} />
          <Dato etiqueta={TEXTOS.mejorCompra} valor={formatearPrecioContrato(resumen?.mejor_compra)} />
          <Dato etiqueta={TEXTOS.mejorVenta} valor={formatearPrecioContrato(resumen?.mejor_venta)} />
          <Dato etiqueta={TEXTOS.diferencial} valor={formatearPrecioContrato(resumen?.diferencial)} />
          <Dato etiqueta={TEXTOS.volumen} valor={formatearNumero(resumen?.volumen)} />
          <Dato etiqueta={TEXTOS.liquidez} valor={formatearPrecioContrato(resumen?.liquidez)} />
        </div>
      )}
    </Tarjeta>
  );
}
