/** Contador hasta la próxima evaluación de señal (fase de operación): el
 * backend recalcula la decisión solo en los minutos `minutos` de cada hora
 * (14, 29, 44, 59 por defecto). Entre una evaluación y otra, la interfaz solo
 * muestra la última decisión emitida, su hora de cálculo y este contador — no
 * se recalcula nada. El próximo instante se deriva del reloj local y de los
 * mismos minutos que expone `GET /system/status`, sin valores fijos aquí. */

import { useEffect, useState } from "react";

import { IconClock } from "./icons";
import { TEXTOS } from "../content/textos";

function proximaEvaluacion(minutos: number[], ahora: Date): Date {
  const orden = [...minutos].sort((a, b) => a - b);
  const base = new Date(ahora);
  base.setSeconds(0, 0);
  for (const minuto of orden) {
    const objetivo = new Date(base);
    objetivo.setMinutes(minuto);
    if (objetivo.getTime() > ahora.getTime()) {
      return objetivo;
    }
  }
  // Todos los minutos programados de esta hora ya pasaron: el próximo es el
  // primero de la hora siguiente. `orden` nunca está vacío aquí (el llamador
  // lo garantiza), pero se usa 0 como respaldo defensivo.
  const siguienteHora = new Date(base);
  siguienteHora.setHours(base.getHours() + 1);
  siguienteHora.setMinutes(orden[0] ?? 0);
  return siguienteHora;
}

function formatearRestante(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const minutos = Math.floor(total / 60);
  const segundos = total % 60;
  return `${String(minutos).padStart(2, "0")}:${String(segundos).padStart(2, "0")}`;
}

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
