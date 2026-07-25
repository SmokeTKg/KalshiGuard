/** Cola de avisos compactos (toasts).
 *
 * Es solo la capa de presentación: la detección de una evaluación nueva, la
 * deduplicación, el sonido y la notificación del navegador siguen viviendo en
 * `useAlertaNuevaEvaluacion` y no se tocan desde aquí. Este hook únicamente
 * decide cuánto tiempo permanece visible cada aviso y permite cerrarlo.
 */

import { useCallback, useEffect, useRef, useState } from "react";

/** Una señal operable merece leerse con calma; una evaluación neutral solo
 * necesita enterarse de que ocurrió. */
const DURACION_OPERABLE_MS = 11_000;
const DURACION_NEUTRAL_MS = 6_000;

export interface Toast {
  id: number;
  codigo: string;
  hora: string;
  motivo: string;
  confianza: string | null;
  calidad: string | null;
  operable: boolean;
}

export type ToastNuevo = Omit<Toast, "id">;

export function useToasts() {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const siguienteId = useRef(1);
  const temporizadores = useRef(new Map<number, number>());

  const cerrar = useCallback((id: number) => {
    setToasts((actuales) => actuales.filter((toast) => toast.id !== id));
    const temporizador = temporizadores.current.get(id);
    if (temporizador !== undefined) {
      window.clearTimeout(temporizador);
      temporizadores.current.delete(id);
    }
  }, []);

  const mostrar = useCallback(
    (nuevo: ToastNuevo) => {
      const id = siguienteId.current;
      siguienteId.current += 1;

      setToasts((actuales) => [...actuales, { ...nuevo, id }]);

      const duracion = nuevo.operable ? DURACION_OPERABLE_MS : DURACION_NEUTRAL_MS;
      const temporizador = window.setTimeout(() => cerrar(id), duracion);
      temporizadores.current.set(id, temporizador);
    },
    [cerrar],
  );

  useEffect(() => {
    const pendientes = temporizadores.current;
    return () => {
      pendientes.forEach((temporizador) => window.clearTimeout(temporizador));
      pendientes.clear();
    };
  }, []);

  return { toasts, mostrar, cerrar };
}
