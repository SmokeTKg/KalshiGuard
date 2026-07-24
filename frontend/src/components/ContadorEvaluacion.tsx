/** Contador hasta la próxima evaluación de señal (fase de operación): el
 * backend recalcula la decisión solo en los minutos `minutos` de cada hora
 * (14, 29, 44, 59 por defecto). Entre una evaluación y otra, la interfaz solo
 * muestra la última decisión emitida, su hora de cálculo y este contador — no
 * se recalcula nada. */

import { useEffect, useState } from "react";

import { IconClock } from "./icons";
import { TEXTOS } from "../content/textos";
import { formatearRestante, proximaEvaluacion } from "../utils/evaluacion";

function formatearHora(iso: string | null): string {
  if (iso === null) {
    return TEXTOS.noDisponible;
  }
  return new Date(iso).toLocaleTimeString("es");
}

interface ContadorEvaluacionProps {
  minutos: number[] | undefined;
  ultimaEvaluacion: string | null;
}

export function ContadorEvaluacion({ minutos, ultimaEvaluacion }: ContadorEvaluacionProps) {
  const [ahora, setAhora] = useState(() => Date.now());

  useEffect(() => {
    const id = window.setInterval(() => setAhora(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const tieneMinutos = minutos !== undefined && minutos.length > 0;
  const restante = tieneMinutos
    ? formatearRestante(proximaEvaluacion(minutos, new Date(ahora)).getTime() - ahora)
    : TEXTOS.noDisponible;

  return (
    <div className="eval-counter">
      <div className="eval-counter__item">
        <span className="eval-counter__label">
          <IconClock />
          {TEXTOS.ultimaEvaluacion}
        </span>
        <span className="eval-counter__value">{formatearHora(ultimaEvaluacion)}</span>
      </div>
      <div className="eval-counter__item">
        <span className="eval-counter__label">
          <IconClock />
          {TEXTOS.proximaEvaluacion}
        </span>
        <span className="eval-counter__value eval-counter__value--mono">{restante}</span>
      </div>
    </div>
  );
}
