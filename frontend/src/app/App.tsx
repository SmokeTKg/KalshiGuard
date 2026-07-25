/** Raíz de la aplicación: proveedor de datos, encabezado, avisos y la vista
 * activa.
 *
 * El sistema de alertas (detección de evaluación nueva, deduplicación, sonido
 * y notificación del navegador) sigue viviendo en sus hooks originales; aquí
 * solo se conecta su salida a la pila de avisos visuales.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";

import { Encabezado } from "../components/Encabezado";
import { PilaToasts } from "../components/PilaToasts";
import { useAlertaNuevaEvaluacion } from "../hooks/useAlertaNuevaEvaluacion";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";
import { useNotificacionesSistema } from "../hooks/useNotificacionesSistema";
import { useSonidoAlerta } from "../hooks/useSonidoAlerta";
import { useToasts } from "../hooks/useToasts";
import { Historial } from "../pages/Historial";
import { Inicio } from "../pages/Inicio";
import type { Vista } from "../types/vista";
import { esSenalOperable } from "../utils/alertas";
import { formatearRestante, proximaEvaluacion } from "../utils/evaluacion";
import { formatearHora, formatearPorcentaje } from "../utils/formato";

/** Un único cliente para toda la aplicación: así dos componentes que piden
 * el mismo dato (por ejemplo la decisión actual, que usan el encabezado y la
 * página de Inicio) comparten una sola petición. Se exporta para que las
 * pruebas puedan vaciar su caché entre casos. */
export const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppInterior />
    </QueryClientProvider>
  );
}

/** Todo lo que usa TanStack Query debe vivir en un hijo del proveedor: los
 * hooks de un componente se ejecutan en el árbol de su padre, no dentro del
 * proveedor que ese mismo componente devuelve como JSX. */
function AppInterior() {
  const [vista, setVista] = useState<Vista>("inicio");
  const { data: estado } = useEstadoSistema();
  const { data: decision } = useDecisionPresentation();

  const sonido = useSonidoAlerta();
  const notificaciones = useNotificacionesSistema();
  const { toasts, mostrar, cerrar } = useToasts();

  const { alerta, cerrarAlerta } = useAlertaNuevaEvaluacion({
    decision,
    minutosEsperados: estado?.evaluacion_minutos,
    reproducirSonido: sonido.reproducir,
    notificar: notificaciones.notificar,
    permisoNotificaciones: notificaciones.permiso,
  });

  // Reloj compartido por el encabezado y la cuenta atrás.
  const [ahora, setAhora] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setAhora(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const minutos = estado?.evaluacion_minutos;
  const cuentaAtras =
    minutos && minutos.length > 0
      ? formatearRestante(proximaEvaluacion(minutos, ahora).getTime() - ahora.getTime())
      : null;

  // Puente entre la detección de evaluaciones nuevas y los avisos visuales.
  // La alerta se consume una sola vez: el hook ya garantiza que no se repita
  // al recargar, al cambiar de vista ni por ticks de precio.
  useEffect(() => {
    if (!alerta) {
      return;
    }
    const operable = esSenalOperable(alerta);
    const confianza =
      alerta.probabilidad?.estimada_porcentaje ?? alerta.probabilidad?.mercado_porcentaje ?? null;

    mostrar({
      codigo: alerta.resultado.codigo,
      hora: formatearHora(alerta.actualizado_en),
      motivo: alerta.resultado.resumen,
      // Los avisos neutrales se quedan en lo esencial (decisión, hora,
      // motivo); confianza y calidad solo acompañan a una señal operable.
      confianza: operable && confianza !== null ? formatearPorcentaje(confianza) : null,
      calidad: operable ? alerta.calidad_datos.nivel : null,
      operable,
    });
    cerrarAlerta();
  }, [alerta, mostrar, cerrarAlerta]);

  const alternarAlertas = useCallback(() => {
    sonido.activar();
    notificaciones.solicitarPermiso();
    sonido.alternarSilencio();
  }, [sonido, notificaciones]);

  return (
    <>
      <Encabezado
        vista={vista}
        onCambiarVista={setVista}
        hora={ahora.toLocaleTimeString("es")}
        proximaEvaluacion={cuentaAtras}
        alertas={{
          silenciadas: sonido.silenciado,
          bloqueadas: notificaciones.permiso === "denied",
          onAlternar: alternarAlertas,
        }}
      />

      <PilaToasts toasts={toasts} onCerrar={cerrar} />

      {vista === "inicio" ? <Inicio proximaEvaluacion={cuentaAtras} /> : <Historial />}
    </>
  );
}
