/** Notificaciones del sistema operativo vía la Notification API del
 * navegador. El permiso solo se solicita ante un gesto explícito del usuario
 * (el control de alertas del encabezado) — nunca automáticamente al cargar
 * la página. Si el permiso se rechaza o el navegador no soporta la API, la
 * aplicación sigue funcionando con normalidad: solo se pierde este canal, la
 * alerta visual y el sonido no dependen de él. */

import { useCallback, useState } from "react";

export type PermisoNotificaciones = "default" | "granted" | "denied" | "no-soportado";

function permisoActual(): PermisoNotificaciones {
  if (typeof Notification === "undefined") {
    return "no-soportado";
  }
  return Notification.permission;
}

export function useNotificacionesSistema() {
  const [permiso, setPermiso] = useState<PermisoNotificaciones>(() => permisoActual());

  const solicitarPermiso = useCallback(() => {
    if (typeof Notification === "undefined") {
      return;
    }
    if (Notification.permission !== "default") {
      setPermiso(Notification.permission);
      return;
    }
    void Notification.requestPermission().then((resultado) => {
      setPermiso(resultado as PermisoNotificaciones);
    });
  }, []);

  const notificar = useCallback((titulo: string, opciones?: NotificationOptions) => {
    if (typeof Notification === "undefined" || Notification.permission !== "granted") {
      return;
    }
    try {
      new Notification(titulo, opciones);
    } catch {
      // Algunos navegadores restringen `new Notification` fuera de un
      // service worker en ciertos contextos; fallar en silencio es
      // preferible a romper la alerta visual, que no depende de esto.
    }
  }, []);

  return { permiso, solicitarPermiso, notificar };
}
