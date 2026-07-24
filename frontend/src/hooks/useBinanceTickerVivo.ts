/** Precio de Bitcoin en tiempo real directamente desde el stream público de
 * Binance (`btcusdt@ticker`, sin autenticación ni clave) — a petición
 * explícita de mostrar el precio "en vivo" sin depender del sondeo periódico
 * del backend. Es una conexión de solo lectura: nunca se llama a `.send(...)`,
 * solo se recibe el stream público de mercado, igual que el cliente de
 * WebSocket de solo lectura del backend (`ReadOnlyWebSocketClient`) — aquí
 * simplemente ocurre en el navegador en vez de en el servidor.
 *
 * Si la conexión aún no abrió o se cortó, el llamador debe usar el último
 * precio real conocido (por ejemplo, el de `GET /bitcoin/resumen`) en vez de
 * inventar un valor — este hook nunca sintetiza un precio, solo reporta
 * `conectado: false` honestamente.
 */

import { useEffect, useRef, useState } from "react";

import type { PuntoPrecio } from "../types/bitcoin";

const URL_STREAM = "wss://stream.binance.com:9443/ws/btcusdt@ticker";
const REINTENTO_MS = 3000;
const MAX_PUNTOS_VIVOS = 240;

interface TickerBinance {
  c: string; // último precio
  P: string; // variación porcentual 24h
}

interface TickerVivo {
  precio: number | null;
  variacion24h: number | null;
  actualizadoEn: number | null;
  conectado: boolean;
  /** Si esta sesión llegó a recibir al menos un mensaje real del stream.
   * Permite distinguir "todavía no conectó" (usar el respaldo del backend
   * en silencio) de "estaba en vivo y se cortó" (mostrar la interrupción
   * explícitamente en vez de solo desaparecer la etiqueta "En vivo"). */
  conectadoAlgunaVez: boolean;
  /** Precios recibidos desde que se abrió esta conexión, para extender el
   * gráfico en tiempo real más allá de la última vela ya persistida por el
   * backend. Se acota a `MAX_PUNTOS_VIVOS` para no crecer sin límite en una
   * sesión larga. */
  historialVivo: PuntoPrecio[];
}

function esTickerValido(valor: unknown): valor is TickerBinance {
  return (
    typeof valor === "object" &&
    valor !== null &&
    typeof (valor as TickerBinance).c === "string" &&
    typeof (valor as TickerBinance).P === "string"
  );
}

export function useBinanceTickerVivo(): TickerVivo {
  const [estado, setEstado] = useState<TickerVivo>({
    precio: null,
    variacion24h: null,
    actualizadoEn: null,
    conectado: false,
    conectadoAlgunaVez: false,
    historialVivo: [],
  });
  const historialRef = useRef<PuntoPrecio[]>([]);

  useEffect(() => {
    // Entornos sin `WebSocket` nativo (por ejemplo jsdom en las pruebas, o un
    // navegador muy antiguo): se queda honestamente en `conectado: false` en
    // vez de lanzar una excepción — el llamador ya sabe usar el último precio
    // conocido de `GET /bitcoin/resumen` como respaldo en ese caso.
    if (typeof WebSocket === "undefined") {
      return;
    }

    let socket: WebSocket | null = null;
    let idReintento: number | undefined;
    let cancelado = false;

    function conectar(): void {
      socket = new WebSocket(URL_STREAM);

      socket.onopen = () => {
        if (!cancelado) {
          setEstado((anterior) => ({ ...anterior, conectado: true }));
        }
      };

      socket.onmessage = (evento) => {
        if (cancelado) return;
        let datos: unknown;
        try {
          datos = JSON.parse(evento.data as string);
        } catch {
          return; // mensaje mal formado: se ignora, nunca se inventa un precio
        }
        if (!esTickerValido(datos)) return;

        const precio = Number.parseFloat(datos.c);
        const variacion24h = Number.parseFloat(datos.P);
        if (!Number.isFinite(precio)) return;

        const ahora = Date.now();
        historialRef.current = [
          ...historialRef.current,
          { tiempo: new Date(ahora).toISOString(), precio },
        ].slice(-MAX_PUNTOS_VIVOS);

        setEstado({
          precio,
          variacion24h: Number.isFinite(variacion24h) ? variacion24h : null,
          actualizadoEn: ahora,
          conectado: true,
          conectadoAlgunaVez: true,
          historialVivo: historialRef.current,
        });
      };

      socket.onclose = () => {
        if (cancelado) return;
        setEstado((anterior) => ({ ...anterior, conectado: false }));
        idReintento = window.setTimeout(conectar, REINTENTO_MS);
      };

      socket.onerror = () => {
        socket?.close();
      };
    }

    conectar();

    return () => {
      cancelado = true;
      if (idReintento !== undefined) {
        window.clearTimeout(idReintento);
      }
      socket?.close();
    };
  }, []);

  return estado;
}
