/** Página de Inicio.
 *
 * Orden de lectura: decisión -> mercado en tiempo real -> evaluación ->
 * datos de Kalshi -> estado del sistema. Cada dato tiene un único lugar
 * principal; esta página solo compone datos que los hooks ya trajeron del
 * backend, sin calcular ninguna señal.
 */

import { useEffect, useMemo, useState } from "react";

import { FranjaSistema } from "../components/FranjaSistema";
import { GraficaPrecio } from "../components/GraficaPrecio";
import { PanelDetalles, type FilaDetalle } from "../components/PanelDetalles";
import { PanelKalshi } from "../components/PanelKalshi";
import { ResumenMercado } from "../components/ResumenMercado";
import { TarjetaDecision } from "../components/TarjetaDecision";
import { TarjetasEvaluacion } from "../components/TarjetasEvaluacion";
import { IconAlerta, IconGrafica, IconProhibido } from "../components/icons";
import { Pildora, Tarjeta, type EstadoFlujo } from "../components/ui";
import { TEXTOS } from "../content/textos";
import { useBinanceTickerVivo } from "../hooks/useBinanceTickerVivo";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";
import { useResumenBitcoin } from "../hooks/useResumenBitcoin";
import { useResumenKalshi } from "../hooks/useResumenKalshi";
import type { PuntoPrecio } from "../types/bitcoin";
import { formatearHora, formatearPorcentaje, formatearPrecio } from "../utils/formato";
import { prepararSerie } from "../utils/grafico";

/** Un precio deja de considerarse "en vivo" si el último tick real tiene más
 * de este tiempo. Evita que la etiqueta "En vivo" acompañe a un dato viejo. */
const UMBRAL_ATRASADO_MS = 15_000;

interface InicioProps {
  /** Cuenta atrás ya formateada; la calcula `App` para que el encabezado y
   * esta página muestren exactamente el mismo valor. */
  proximaEvaluacion: string | null;
}

export function Inicio({ proximaEvaluacion }: InicioProps) {
  const { data: estado } = useEstadoSistema();
  const { data: decision, isLoading, isError } = useDecisionPresentation();
  const { data: resumen, isLoading: cargandoPrecios, isError: errorPrecios } = useResumenBitcoin();
  const { data: kalshi } = useResumenKalshi(decision?.mercado?.id);
  const ticker = useBinanceTickerVivo();
  const [detallesAbiertos, setDetallesAbiertos] = useState(false);

  // Reloj de un segundo: solo para decidir si el último tick ya es viejo.
  const [ahora, setAhora] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setAhora(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  // La serie se recalcula solo cuando llegan datos nuevos (no cada segundo).
  const serie = useMemo(() => {
    const historicos: PuntoPrecio[] = resumen?.serie_precios ?? [];
    const combinados =
      ticker.historialVivo.length === 0 ? historicos : [...historicos, ...ticker.historialVivo];
    return prepararSerie(combinados, Date.now());
  }, [resumen, ticker.historialVivo]);

  const ultimo = serie.length > 0 ? serie[serie.length - 1] : undefined;
  const primero = serie.length > 0 ? serie[0] : undefined;

  // El precio grande es el último punto real de la gráfica cuando existe, así
  // que ambos no pueden discrepar nunca.
  const precio = ultimo?.valor ?? ticker.precio ?? resumen?.precio_actual ?? null;
  const actualizadoEn = ultimo
    ? ultimo.tiempo * 1000
    : (ticker.actualizadoEn ?? resumen?.actualizado_en ?? null);
  const variacion = ticker.conectado
    ? ticker.variacion24h
    : (resumen?.variacion_24h_porcentaje ?? ticker.variacion24h);

  const edadMs = actualizadoEn === null ? null : ahora - new Date(actualizadoEn).getTime();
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

  const filasDetalle: FilaDetalle[] = decision
    ? [
        { clave: TEXTOS.detalleTituloOriginal, valor: decision.mercado.pregunta },
        { clave: TEXTOS.detalleIdentificador, valor: decision.mercado.id, mono: true },
        { clave: TEXTOS.detalleMomento, valor: formatearHora(decision.actualizado_en) },
        { clave: TEXTOS.columnaDecision, valor: decision.resultado.codigo },
        {
          clave: TEXTOS.detalleProbabilidadEstimada,
          valor: formatearPorcentaje(decision.probabilidad?.estimada_porcentaje ?? null),
        },
        {
          clave: TEXTOS.probabilidadMercado,
          valor: formatearPorcentaje(decision.probabilidad?.mercado_porcentaje ?? null),
        },
        { clave: TEXTOS.riesgo, valor: decision.riesgo.nivel },
        { clave: TEXTOS.calidadDatos, valor: decision.calidad_datos.nivel },
        { clave: TEXTOS.motor, valor: decision.motor_origen },
        { clave: TEXTOS.aprendizaje, valor: decision.aprendizaje_estado },
        {
          clave: TEXTOS.detalleMotivos,
          valor:
            decision.razones.length > 0 ? (
              <ul style={{ margin: 0, paddingLeft: "1.1em" }}>
                {decision.razones.map((razon) => (
                  <li key={razon}>{razon}</li>
                ))}
              </ul>
            ) : (
              TEXTOS.noDisponible
            ),
        },
      ]
    : [];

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

          <section className="mercado" aria-label={TEXTOS.precioBitcoin}>
            <Tarjeta
              titulo={TEXTOS.precioBitcoin}
              icono={<IconGrafica />}
              tituloId="titulo-grafica"
              accion={<Pildora>{TEXTOS.ultimos15Minutos}</Pildora>}
            >
              <p className="grafica__precio">
                <span className="grafica__precio-valor">{formatearPrecio(precio)}</span>
              </p>
              <GraficaPrecio
                puntos={serie}
                cargando={cargandoPrecios}
                error={errorPrecios && serie.length === 0}
                subiendo={(ultimo?.valor ?? 0) >= (primero?.valor ?? 0)}
              />
            </Tarjeta>

            <ResumenMercado
              precio={precio}
              estadoFlujo={estadoFlujo}
              variacion24h={variacion}
              actualizadoEn={actualizadoEn}
              proximaEvaluacion={proximaEvaluacion}
              cierraEnSegundos={decision.mercado.tiempo_restante_segundos}
              binanceConectado={estado?.binance_conectado ?? false}
              kalshiConectado={estado?.kalshi_conectado ?? false}
            />
          </section>

          <TarjetasEvaluacion decision={decision} />

          <PanelKalshi resumen={kalshi} />
        </>
      )}

      <FranjaSistema
        binanceConectado={estado?.binance_conectado ?? false}
        kalshiConectado={estado?.kalshi_conectado ?? false}
        datosActualizados={estado?.datos_actualizados ?? false}
        motor={decision?.motor_origen ?? TEXTOS.noDisponible}
      />

      <p className="evaluacion__nota">{TEXTOS.avisoRiesgo}</p>

      {detallesAbiertos && decision && (
        <PanelDetalles
          titulo={TEXTOS.detalleEvaluacion}
          filas={filasDetalle}
          onCerrar={() => setDetallesAbiertos(false)}
        />
      )}
    </main>
  );
}
