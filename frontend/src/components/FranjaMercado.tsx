/** Franja compacta de mercado en tiempo real: cuatro bloques y nada más.
 *
 * El precio proviene directamente del último tick real del WebSocket de
 * Binance (no de ninguna serie derivada), y su etiqueta de estado depende de
 * la frescura real de ese tick, no de que el proceso siga encendido.
 *
 * No repite la próxima evaluación (ya está en el encabezado y en la tarjeta
 * de decisión) ni el estado de las fuentes (vive en "Ver detalles").
 */

import { IconBase, IconReloj, IconSube, IconBaja } from "./icons";
import { IndicadorFlujo, Tarjeta, type EstadoFlujo } from "./ui";
import { TEXTOS } from "../content/textos";
import { formatearDuracion, formatearEdad, formatearHora, formatearPrecio, formatearVariacion } from "../utils/formato";

interface FranjaMercadoProps {
  precio: number | null;
  estadoFlujo: EstadoFlujo;
  variacion24h: number | null;
  actualizadoEn: number | null;
  edadMs: number | null;
  cierraEnSegundos: number | null;
}

export function FranjaMercado({
  precio,
  estadoFlujo,
  variacion24h,
  actualizadoEn,
  edadMs,
  cierraEnSegundos,
}: FranjaMercadoProps) {
  const edad = formatearEdad(edadMs);
  const subiendo = variacion24h !== null && variacion24h >= 0;

  return (
    <Tarjeta className="franja">
      <div className="franja__bloque">
        <span className="franja__etiqueta">
          <IconBase />
          {TEXTOS.precioBitcoin}
        </span>
        <span className="franja__valor">{formatearPrecio(precio)}</span>
        <span className="franja__pie">
          <IndicadorFlujo estado={estadoFlujo} />
          <span className="franja__fuente">{TEXTOS.fuenteBinance}</span>
        </span>
      </div>

      <div className="franja__bloque">
        <span className="franja__etiqueta">
          {subiendo ? <IconSube /> : <IconBaja />}
          {TEXTOS.cambio24h}
        </span>
        <span
          className={`franja__valor ${
            variacion24h === null ? "franja__valor--apagado" : subiendo ? "franja__valor--success" : "franja__valor--danger"
          }`}
        >
          {formatearVariacion(variacion24h)}
        </span>
      </div>

      <div className="franja__bloque">
        <span className="franja__etiqueta">
          <IconReloj />
          {TEXTOS.ultimaActualizacion}
        </span>
        <span className={`franja__valor ${actualizadoEn === null ? "franja__valor--apagado" : ""}`}>
          {formatearHora(actualizadoEn)}
        </span>
        {edad && <span className="franja__pie">{edad}</span>}
      </div>

      <div className="franja__bloque">
        <span className="franja__etiqueta">{TEXTOS.cierreMercado}</span>
        <span
          className={`franja__valor ${cierraEnSegundos === null ? "franja__valor--apagado" : ""}`}
        >
          {formatearDuracion(cierraEnSegundos)}
        </span>
      </div>
    </Tarjeta>
  );
}
