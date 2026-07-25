/** Franja compacta de cierre: si las dos fuentes están conectadas, si los
 * datos se consideran actualizados y qué motor está produciendo las
 * decisiones. Cuatro indicadores cortos, sin frases largas dentro de cajas
 * pequeñas ni nombres técnicos internos. */

import { IconBase, IconConectado, IconDesconectado, IconMotor } from "./icons";
import { Tarjeta } from "./ui";
import { TEXTOS } from "../content/textos";
import type { Tono } from "../utils/decision";

interface Indicador {
  etiqueta: string;
  valor: string;
  tono: Tono;
  icono: JSX.Element;
}

interface FranjaSistemaProps {
  binanceConectado: boolean;
  kalshiConectado: boolean;
  datosActualizados: boolean;
  motor: string;
}

export function FranjaSistema({
  binanceConectado,
  kalshiConectado,
  datosActualizados,
  motor,
}: FranjaSistemaProps) {
  const conexion = (activo: boolean): Pick<Indicador, "valor" | "tono" | "icono"> => ({
    valor: activo ? TEXTOS.conectado : TEXTOS.desconectado,
    tono: activo ? "success" : "danger",
    icono: activo ? <IconConectado /> : <IconDesconectado />,
  });

  const indicadores: Indicador[] = [
    { etiqueta: TEXTOS.binance, ...conexion(binanceConectado) },
    { etiqueta: TEXTOS.kalshi, ...conexion(kalshiConectado) },
    {
      etiqueta: TEXTOS.datosActualizados,
      valor: datosActualizados ? TEXTOS.si : TEXTOS.no,
      tono: datosActualizados ? "success" : "warning",
      icono: <IconBase />,
    },
    { etiqueta: TEXTOS.motorActivo, valor: motor, tono: "primary" as Tono, icono: <IconMotor /> },
  ];

  return (
    <Tarjeta titulo={TEXTOS.estadoSistema} icono={<IconMotor />} tituloId="titulo-sistema">
      <div className="sistema">
        {indicadores.map((indicador) => (
          <div className="sistema__item" key={indicador.etiqueta}>
            <span className={`sistema__icono tono-${indicador.tono}`}>{indicador.icono}</span>
            <span className="dato">
              <span className="dato__etiqueta">{indicador.etiqueta}</span>
              <span className="dato__valor dato__valor--apagado">{indicador.valor}</span>
            </span>
          </div>
        ))}
      </div>
    </Tarjeta>
  );
}
