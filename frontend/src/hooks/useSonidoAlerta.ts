/** Sonido corto para señales operables nuevas (SUBE/BAJA). Se sintetiza con
 * la Web Audio API en vez de cargar un archivo de audio externo — nada que
 * descargar, nada que empaquetar. Los navegadores bloquean el audio
 * autónomo sin un gesto previo del usuario; `activar()` es ese gesto
 * (disparado por el mismo control de alertas del encabezado, sección 5:
 * "una interacción inicial discreta", nunca automático al cargar la
 * página). El silencio se recuerda entre sesiones en `localStorage`. */

import { useCallback, useEffect, useRef, useState } from "react";

const CLAVE_SILENCIADO = "kalshiguard.alertas.sonido_silenciado";

interface VentanaConAudioWebkit {
  webkitAudioContext?: typeof AudioContext;
}

function leerSilenciado(): boolean {
  try {
    return window.localStorage.getItem(CLAVE_SILENCIADO) === "1";
  } catch {
    return false;
  }
}

function guardarSilenciado(valor: boolean): void {
  try {
    window.localStorage.setItem(CLAVE_SILENCIADO, valor ? "1" : "0");
  } catch {
    // Se ignora: la preferencia simplemente no persiste entre sesiones.
  }
}

function obtenerConstructorAudioContext(): typeof AudioContext | undefined {
  if (typeof window === "undefined") {
    return undefined;
  }
  return window.AudioContext ?? (window as unknown as VentanaConAudioWebkit).webkitAudioContext;
}

export function useSonidoAlerta() {
  const contextoRef = useRef<AudioContext | null>(null);
  const [silenciado, setSilenciado] = useState<boolean>(() => leerSilenciado());

  const obtenerContexto = useCallback((): AudioContext | null => {
    const Constructor = obtenerConstructorAudioContext();
    if (!Constructor) {
      return null;
    }
    if (!contextoRef.current) {
      contextoRef.current = new Constructor();
    }
    return contextoRef.current;
  }, []);

  const activar = useCallback(() => {
    const contexto = obtenerContexto();
    if (contexto?.state === "suspended") {
      void contexto.resume();
    }
  }, [obtenerContexto]);

  const alternarSilencio = useCallback(() => {
    setSilenciado((anterior) => {
      const nuevo = !anterior;
      guardarSilenciado(nuevo);
      return nuevo;
    });
  }, []);

  const reproducir = useCallback(() => {
    if (silenciado) {
      return;
    }
    const contexto = obtenerContexto();
    if (!contexto) {
      return;
    }
    // Dos tonos ascendentes, breves y con una envolvente suave — profesional
    // y discreto, no una alarma. ~340ms de principio a fin.
    const ahora = contexto.currentTime;
    const oscilador = contexto.createOscillator();
    const ganancia = contexto.createGain();
    oscilador.type = "sine";
    oscilador.frequency.setValueAtTime(880, ahora);
    oscilador.frequency.linearRampToValueAtTime(1318.5, ahora + 0.14);
    ganancia.gain.setValueAtTime(0, ahora);
    ganancia.gain.linearRampToValueAtTime(0.16, ahora + 0.02);
    ganancia.gain.linearRampToValueAtTime(0, ahora + 0.32);
    oscilador.connect(ganancia);
    ganancia.connect(contexto.destination);
    oscilador.start(ahora);
    oscilador.stop(ahora + 0.34);
  }, [silenciado, obtenerContexto]);

  useEffect(() => {
    return () => {
      contextoRef.current?.close().catch(() => undefined);
    };
  }, []);

  return { silenciado, activar, alternarSilencio, reproducir };
}
