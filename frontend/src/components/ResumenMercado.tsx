/** Resumen del mercado: la columna derecha de la fila "mercado en tiempo
 * real". Es el único lugar de la página donde viven el precio actual, el
 * cambio de 24 h, la última actualización y las conexiones — ninguna otra
 * tarjeta repite estos datos. */

import { IconBase, IconCalendario, IconConectado, IconDesconectado, IconReloj } from "./icons";
import { Dato, DatoTexto, IndicadorFlujo, Tarjeta, type EstadoFlujo } from "./ui";
import { TEXTOS } from "../content/textos";
import { formatearDuracion, formatearHora, formatearPrecio, formatearVariacion } from "../utils/formato";

interface ResumenMercadoProps {
  precio: number | null;
  estadoFlujo: EstadoFlujo;
  variacion24h: number | null;
  actualizadoEn: number | string | null;
  proximaEvaluacion: string | null;
  cierraEnSegundos: number | null;
  binanceConectado: boolean;
  kalshiConectado: boolean;
}

export function ResumenMercado({
  precio,
  estadoFlujo,
  variacion24h,
  actualizadoEn,
  proximaEvaluacion,
  cierraEnSegundos,
  binanceConectado,
  kalshiConectado,
}: ResumenMercadoProps) {
  return (
    <Tarjeta
      className="mercado__resumen"
      titulo={TEXTOS.resumenMercado}
      icono={<IconBase />}
      tituloId="titulo-resumen"
      accion={<IndicadorFlujo estado={estadoFlujo} />}
    >
      <div className="resumen-grid">
        <Dato
          etiqueta={TEXTOS.precioActual}
          valor={formatearPrecio(precio)}
          apagado={precio === null}
        />
        <Dato
          etiqueta={TEXTOS.cambio24h}
          valor={formatearVariacion(variacion24h)}
          apagado={variacion24h === null}
          tono={
            variacion24h === null ? undefined : variacion24h >= 0 ? "success" : "danger"
          }
        />
        <DatoTexto
          etiqueta={TEXTOS.ultimaActualizacion}
          valor={formatearHora(actualizadoEn)}
          icono={<IconReloj />}
        />
        <DatoTexto
          etiqueta={TEXTOS.proximaEvaluacion}
          valor={proximaEvaluacion ?? TEXTOS.noDisponible}
          icono={<IconCalendario />}
        />
        <DatoTexto etiqueta={TEXTOS.cierraEn} valor={formatearDuracion(cierraEnSegundos)} />
        <div />
        <Dato
          etiqueta={TEXTOS.binance}
          valor={binanceConectado ? TEXTOS.conectado : TEXTOS.desconectado}
          icono={binanceConectado ? <IconConectado /> : <IconDesconectado />}
          tono={binanceConectado ? "success" : "danger"}
        />
        <Dato
          etiqueta={TEXTOS.kalshi}
          valor={kalshiConectado ? TEXTOS.conectado : TEXTOS.desconectado}
          icono={kalshiConectado ? <IconConectado /> : <IconDesconectado />}
          tono={kalshiConectado ? "success" : "danger"}
        />
      </div>
    </Tarjeta>
  );
}
