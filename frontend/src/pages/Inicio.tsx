/** Página de Inicio.
 *
 * Responde, en una sola pantalla y sin ruido: ¿SUBE, BAJA o NO OPERAR?,
 * ¿con cuánta confianza?, ¿a qué precio está Bitcoin y desde cuándo?,
 * ¿cuándo es la próxima evaluación?, ¿cuánto riesgo hay? y ¿los datos son
 * fiables?
 *
 * Todo lo demás — identificador y título original del mercado, motor activo,
 * estado del aprendizaje, motivos completos, ventaja, intervalo y estado de
 * cada fuente — existe, pero vive en "Ver detalles".
 */

import { useEffect, useState } from "react";

import { FranjaKalshi, kalshiSinActividad } from "../components/FranjaKalshi";
import { FranjaMercado } from "../components/FranjaMercado";
import { PanelDetalles, type FilaDetalle } from "../components/PanelDetalles";
import { TarjetaDecision } from "../components/TarjetaDecision";
import { TarjetasEvaluacion } from "../components/TarjetasEvaluacion";
import { IconAlerta, IconProhibido } from "../components/icons";
import { Tarjeta, type EstadoFlujo } from "../components/ui";
import { TEXTOS } from "../content/textos";
import { useBinanceTickerVivo } from "../hooks/useBinanceTickerVivo";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";
import { useResumenBitcoin } from "../hooks/useResumenBitcoin";
import { useResumenKalshi } from "../hooks/useResumenKalshi";
import {
  formatearDuracion,
  formatearHora,
  formatearNumero,
  formatearPorcentaje,
  formatearPrecioContrato,
} from "../utils/formato";

/** Pasado este tiempo sin un tick nuevo, el precio deja de anunciarse como
 * "En vivo": un dato viejo nunca debe presentarse como si fuera actual. */
const UMBRAL_ATRASADO_MS = 15_000;

interface InicioProps {
  /** Cuenta atrás ya formateada; la calcula `App` para que el encabezado y
   * esta página muestren exactamente el mismo valor. */
  proximaEvaluacion: string | null;
}

export function Inicio({ proximaEvaluacion }: InicioProps) {
  const { data: estado } = useEstadoSistema();
  const { data: decision, isLoading, isError } = useDecisionPresentation();
  const { data: resumen } = useResumenBitcoin();
  const { data: kalshi } = useResumenKalshi(decision?.mercado?.id);
  const ticker = useBinanceTickerVivo();
  const [detallesAbiertos, setDetallesAbiertos] = useState(false);

  // Reloj de un segundo: mantiene vivos la edad del último tick y la cuenta
  // atrás hasta el cierre, ambos derivados de marcas de tiempo reales.
  const [ahora, setAhora] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setAhora(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  // El precio es el último tick real del WebSocket. Si aún no abrió o se
  // cortó, se cae al último valor real que ya tenía el backend — nunca a un
  // dato inventado.
  const precio = ticker.precio ?? resumen?.precio_actual ?? null;
  const actualizadoEn =
    ticker.actualizadoEn ??
    (resumen?.actualizado_en ? new Date(resumen.actualizado_en).getTime() : null);
  const variacion = ticker.conectado
    ? ticker.variacion24h
    : (resumen?.variacion_24h_porcentaje ?? ticker.variacion24h);

  const edadMs = actualizadoEn === null ? null : ahora - actualizadoEn;
  const estadoFlujo: EstadoFlujo =
    precio === null
      ? "sin-datos"
      : ticker.conectado
        ? edadMs !== null && edadMs > UMBRAL_ATRASADO_MS
          ? "atrasado"
          : "vivo"
        : ticker.conectadoAlgunaVez
          ? "interrumpido"
          : "atrasado";

  // El cierre se recalcula cada segundo desde la marca real del mercado, no
  // desde el valor congelado en la última evaluación.
  const cierraEnSegundos = decision?.mercado?.cierre
    ? Math.max(0, Math.floor((new Date(decision.mercado.cierre).getTime() - ahora) / 1000))
    : (decision?.mercado?.tiempo_restante_segundos ?? null);

  const mostrarKalshi = !kalshiSinActividad(kalshi);

  return (
    <main className="contenedor pagina">
      {isLoading && (
        <Tarjeta>
          <p className="fila-carga">
            <span className="girador" aria-hidden="true" />
            {TEXTOS.cargando}
          </p>
        </Tarjeta>
      )}

      {isError && (
        <p className="aviso-banda" role="alert">
          <IconAlerta />
          {TEXTOS.sinConexionBackend}
        </p>
      )}

      {!isLoading && !isError && !decision?.mercado && (
        <Tarjeta>
          <div className="estado-vacio">
            <IconProhibido />
            <p className="estado-vacio__titulo">{TEXTOS.sinMercados}</p>
            <p>{TEXTOS.sinMercadosDetalle}</p>
          </div>
        </Tarjeta>
      )}

      {decision?.mercado && (
        <>
          <TarjetaDecision
            decision={decision}
            proximaEvaluacion={proximaEvaluacion}
            onVerDetalles={() => setDetallesAbiertos(true)}
          />

          <FranjaMercado
            precio={precio}
            estadoFlujo={estadoFlujo}
            variacion24h={variacion}
            actualizadoEn={actualizadoEn}
            edadMs={edadMs}
            cierraEnSegundos={cierraEnSegundos}
          />

          <TarjetasEvaluacion decision={decision} />

          {mostrarKalshi && kalshi && <FranjaKalshi resumen={kalshi} />}
        </>
      )}

      {detallesAbiertos && decision && (
        <PanelDetalles
          titulo={TEXTOS.detalleEvaluacion}
          filas={filasDetalle({ decision, kalshi, estado, cierraEnSegundos, actualizadoEn })}
          onCerrar={() => setDetallesAbiertos(false)}
        />
      )}
    </main>
  );
}

type ParametrosDetalle = {
  decision: NonNullable<ReturnType<typeof useDecisionPresentation>["data"]>;
  kalshi: ReturnType<typeof useResumenKalshi>["data"];
  estado: ReturnType<typeof useEstadoSistema>["data"];
  cierraEnSegundos: number | null;
  actualizadoEn: number | null;
};

/** Toda la información secundaria en un solo sitio, para que la pantalla
 * principal no tenga que cargar con ella. */
function filasDetalle({
  decision,
  kalshi,
  estado,
  cierraEnSegundos,
  actualizadoEn,
}: ParametrosDetalle): FilaDetalle[] {
  const filas: FilaDetalle[] = [
    { clave: TEXTOS.detalleTituloOriginal, valor: decision.mercado.pregunta },
    { clave: TEXTOS.detalleIdentificador, valor: decision.mercado.id, mono: true },
    { clave: TEXTOS.estadoMercado, valor: decision.mercado.estado },
    { clave: TEXTOS.cierreMercado, valor: formatearDuracion(cierraEnSegundos) },
    { clave: TEXTOS.motorActivo, valor: decision.motor_origen },
    { clave: TEXTOS.aprendizaje, valor: decision.aprendizaje_estado },
    {
      clave: TEXTOS.detalleProbabilidadEstimada,
      valor: formatearPorcentaje(decision.probabilidad?.estimada_porcentaje ?? null),
    },
    {
      clave: TEXTOS.probabilidadMercado,
      valor: formatearPorcentaje(decision.probabilidad?.mercado_porcentaje ?? null),
    },
  ];

  if (decision.probabilidad?.intervalo_texto) {
    filas.push({ clave: TEXTOS.intervaloEstimado, valor: decision.probabilidad.intervalo_texto });
  }

  if (decision.ventaja) {
    filas.push({
      clave: TEXTOS.ventaja,
      valor: `${decision.ventaja.puntos} ${TEXTOS.ventajaPuntos} ${
        decision.ventaja.puntos >= 0 ? TEXTOS.ventajaFavorable : TEXTOS.ventajaDesfavorable
      }`,
    });
  }

  filas.push(
    { clave: TEXTOS.riesgo, valor: `${decision.riesgo.nivel} — ${decision.riesgo.texto}` },
    {
      clave: TEXTOS.calidadDatos,
      valor: `${decision.calidad_datos.nivel} — ${decision.calidad_datos.texto}`,
    },
    {
      clave: TEXTOS.detalleMotivos,
      valor:
        decision.razones.length > 0 ? (
          <ul className="panel__motivos">
            {decision.razones.map((razon) => (
              <li key={razon}>{razon}</li>
            ))}
          </ul>
        ) : (
          TEXTOS.noDisponible
        ),
    },
  );

  // Estado de cada fuente: aquí, no ocupando una sección propia en Inicio.
  filas.push(
    {
      clave: TEXTOS.binance,
      valor: `${estado?.binance_conectado ? TEXTOS.conectado : TEXTOS.desconectado} · ${TEXTOS.ultimaActualizacion}: ${formatearHora(actualizadoEn)}`,
    },
    {
      clave: TEXTOS.kalshi,
      valor: `${estado?.kalshi_conectado ? TEXTOS.conectado : TEXTOS.desconectado} · ${TEXTOS.ultimaActualizacion}: ${formatearHora(kalshi?.actualizado_en ?? null)}`,
    },
    {
      clave: TEXTOS.datosActualizados,
      valor: estado?.datos_actualizados ? TEXTOS.si : TEXTOS.no,
    },
  );

  // Los precios de Kalshi solo aparecen aquí cuando la franja de Inicio no
  // los mostró (sin actividad); si ya están arriba, no se repiten.
  if (kalshiSinActividad(kalshi)) {
    filas.push({ clave: TEXTOS.datosKalshi, valor: TEXTOS.kalshiSinActividad });
  } else if (kalshi) {
    filas.push(
      { clave: TEXTOS.volumen, valor: formatearNumero(kalshi.volumen) },
      { clave: TEXTOS.liquidez, valor: formatearPrecioContrato(kalshi.liquidez) },
    );
  }

  return filas;
}
