/** Orquesta la detección de una evaluación nueva (sección de alertas):
 * compara la clave de la decisión actual contra la última vista (persistida
 * en `localStorage`, sección `registroAlertas`), y si de verdad cambió:
 *
 * - Muestra el aviso visual para CUALQUIER evaluación nueva (operable o no —
 *   los seis estados tienen su propio color, sección 3 de la especificación).
 * - Solo reproduce sonido y envía una notificación del sistema cuando la
 *   nueva evaluación es una señal operable de verdad (sección 4).
 * - Registra la evaluación (calidad de datos, si fue operable, si se
 *   notificó) para que la página de Historial pueda mostrarlo.
 *
 * En la primera carga de la aplicación en este navegador (sin ninguna clave
 * previa en `localStorage`), la decisión actual se guarda como "ya vista"
 * sin disparar nada — no es una evaluación nueva desde la perspectiva del
 * usuario, es simplemente el estado con el que abrió la aplicación. */

import { useCallback, useEffect, useRef, useState } from "react";

import type { DecisionPresentacion } from "../types/presentacion";
import { claveEvaluacion, esMinutoDeEvaluacionEsperado, esSenalOperable } from "../utils/alertas";
import {
  guardarUltimaClaveVista,
  obtenerUltimaClaveVista,
  registrarEvaluacion,
} from "../utils/registroAlertas";
import type { PermisoNotificaciones } from "./useNotificacionesSistema";

interface UseAlertaNuevaEvaluacionParams {
  decision: DecisionPresentacion | undefined;
  minutosEsperados: number[] | undefined;
  reproducirSonido: () => void;
  notificar: (titulo: string, opciones?: NotificationOptions) => void;
  permisoNotificaciones: PermisoNotificaciones;
}

export function useAlertaNuevaEvaluacion({
  decision,
  minutosEsperados,
  reproducirSonido,
  notificar,
  permisoNotificaciones,
}: UseAlertaNuevaEvaluacionParams) {
  const [alerta, setAlerta] = useState<DecisionPresentacion | null>(null);
  // `undefined` = todavía no se leyó `localStorage`; `null` = se leyó y no
  // había nada guardado (primera vez que este navegador ve la aplicación).
  const claveVistaRef = useRef<string | null | undefined>(undefined);

  useEffect(() => {
    if (claveVistaRef.current === undefined) {
      claveVistaRef.current = obtenerUltimaClaveVista();
    }
  }, []);

  useEffect(() => {
    if (!decision?.mercado || claveVistaRef.current === undefined) {
      return;
    }

    const clave = claveEvaluacion(decision.mercado.id, decision.actualizado_en);
    if (clave === claveVistaRef.current) {
      return;
    }

    const esPrimeraCarga = claveVistaRef.current === null;
    claveVistaRef.current = clave;
    guardarUltimaClaveVista(clave);

    if (esPrimeraCarga) {
      return;
    }

    if (!esMinutoDeEvaluacionEsperado(decision.actualizado_en, minutosEsperados ?? [])) {
      return;
    }

    const operable = esSenalOperable(decision);
    const notificado = operable && permisoNotificaciones === "granted";

    registrarEvaluacion({
      clave,
      fecha: decision.actualizado_en,
      calidadDatos: decision.calidad_datos.nivel,
      operable,
      notificado,
    });

    setAlerta(decision);

    if (operable) {
      reproducirSonido();
      if (notificado) {
        const probabilidad =
          decision.probabilidad?.estimada_porcentaje ?? decision.probabilidad?.mercado_porcentaje;
        notificar("KalshiGuard", {
          body: [
            decision.resultado.codigo,
            probabilidad !== null && probabilidad !== undefined ? `${probabilidad} %` : null,
            new Date(decision.actualizado_en).toLocaleTimeString("es"),
            decision.resultado.resumen,
          ]
            .filter(Boolean)
            .join(" · "),
        });
      }
    }
  }, [decision, minutosEsperados, reproducirSonido, notificar, permisoNotificaciones]);

  // Estable entre renders: quien consume la alerta (la capa de avisos) la
  // limpia dentro de un efecto, y una función nueva en cada render volvería
  // a disparar ese efecto sin fin.
  const cerrarAlerta = useCallback(() => setAlerta(null), []);

  return { alerta, cerrarAlerta };
}
