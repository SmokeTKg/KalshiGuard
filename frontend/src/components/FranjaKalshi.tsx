/** Franja compacta con los precios de contrato de Kalshi.
 *
 * Solo se renderiza cuando hay actividad real. Sin volumen ni liquidez, los
 * precios de un mercado binario son el residuo mecánico de un contrato sin
 * operar (SÍ en 0, NO en 1 por complementariedad): mostrarlos sería ruido, y
 * mostrar una tarjeta que solo dice "no hay datos" también. En ese caso la
 * sección desaparece por completo.
 *
 * No repite estado del mercado, cierre, conexión ni hora de actualización:
 * todo eso ya tiene su sitio en la franja de mercado o en "Ver detalles".
 */

import { IconCapas } from "./icons";
import { Tarjeta } from "./ui";
import { TEXTOS } from "../content/textos";
import type { ResumenKalshi } from "../types/kalshi";
import { formatearPrecioContrato } from "../utils/formato";

function sinValor(valor: number | null | undefined): boolean {
  return valor === null || valor === undefined || valor === 0;
}

/** `true` cuando la cotización no aporta nada que ayude a decidir. */
export function kalshiSinActividad(resumen: ResumenKalshi | undefined): boolean {
  if (!resumen?.disponible) {
    return true;
  }
  return sinValor(resumen.volumen) && sinValor(resumen.liquidez);
}

export function FranjaKalshi({ resumen }: { resumen: ResumenKalshi }) {
  const campos = [
    { etiqueta: TEXTOS.precioSi, valor: resumen.precio_yes },
    { etiqueta: TEXTOS.precioNo, valor: resumen.precio_no },
    { etiqueta: TEXTOS.mejorCompra, valor: resumen.mejor_compra },
    { etiqueta: TEXTOS.mejorVenta, valor: resumen.mejor_venta },
    { etiqueta: TEXTOS.diferencial, valor: resumen.diferencial },
  ];

  return (
    <Tarjeta className="franja franja--kalshi">
      {campos.map((campo) => (
        <div className="franja__bloque" key={campo.etiqueta}>
          <span className="franja__etiqueta">
            <IconCapas />
            {campo.etiqueta}
          </span>
          <span className="franja__valor franja__valor--sm">
            {formatearPrecioContrato(campo.valor)}
          </span>
        </div>
      ))}
    </Tarjeta>
  );
}
