/** Pila de avisos compactos, anclada a una esquina y nunca bloqueante: no hay
 * modal, fondo oscurecido ni ventana centrada — la interfaz sigue siendo
 * usable mientras un aviso está visible.
 *
 * Accesibilidad: una señal operable (SUBE/BAJA) se anuncia como `assertive`
 * porque es una oportunidad con caducidad; una evaluación neutral se anuncia
 * como `polite` para no interrumpir al usuario. */

import { IconCerrar } from "./icons";
import { InsigniaDecision, estiloTono } from "./ui";
import { TEXTOS } from "../content/textos";
import type { Toast } from "../hooks/useToasts";
import { tonoDecision } from "../utils/decision";

interface PilaToastsProps {
  toasts: Toast[];
  onCerrar: (id: number) => void;
}

export function PilaToasts({ toasts, onCerrar }: PilaToastsProps) {
  if (toasts.length === 0) {
    return null;
  }

  return (
    <div className="toasts">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className="toast"
          style={estiloTono(tonoDecision(toast.codigo))}
          role={toast.operable ? "alert" : "status"}
          aria-live={toast.operable ? "assertive" : "polite"}
        >
          <div className="toast__cuerpo">
            <div className="toast__cabecera">
              <InsigniaDecision codigo={toast.codigo} />
              <span className="toast__hora">{toast.hora}</span>
            </div>

            {toast.confianza && (
              <span className="toast__confianza">
                {TEXTOS.confianza}: {toast.confianza}
              </span>
            )}

            <p className="toast__motivo">{toast.motivo}</p>

            {toast.calidad && (
              <span className="toast__calidad">
                {TEXTOS.calidadDatos}: {toast.calidad}
              </span>
            )}
          </div>

          <button
            type="button"
            className="boton boton--icono"
            onClick={() => onCerrar(toast.id)}
            aria-label={TEXTOS.cerrarAviso}
          >
            <IconCerrar />
          </button>
        </div>
      ))}
    </div>
  );
}
