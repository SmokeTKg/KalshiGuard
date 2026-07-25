/** Página de Historial.
 *
 * La tabla muestra solo las siete columnas que ayudan a leer una evaluación;
 * todo lo técnico (identificador, título original de Kalshi, motivos
 * completos, si fue operable o notificada) vive en el panel de detalles que
 * se abre al seleccionar una fila.
 *
 * El backend devuelve una página de registros; la paginación de la tabla es
 * en cliente sobre esa página, sin tocar ningún endpoint.
 */

import { useEffect, useMemo, useState } from "react";

import { PanelDetalles, type FilaDetalle } from "../components/PanelDetalles";
import { IconBuscar, IconProhibido } from "../components/icons";
import { Tarjeta } from "../components/ui";
import { TEXTOS } from "../content/textos";
import { useHistorial } from "../hooks/useHistorial";
import { useMetricas } from "../hooks/useMetricas";
import type { DecisionHistorialItem } from "../types/historial";
import { nombreMercadoLegible, tonoDecision, tonoNivel } from "../utils/decision";
import { formatearFechaHora, formatearPorcentaje } from "../utils/formato";
import { claveEvaluacion } from "../utils/alertas";
import { obtenerRegistroPorClave } from "../utils/registroAlertas";

/** Cuántos registros recientes se traen del backend para trabajar. Es el
 * máximo que acepta `GET /decisions/history` (`limit` está acotado a 200 en
 * el contrato actual); pedir más devuelve 422. */
const REGISTROS_CARGADOS = 200;

/** Mínimo de señales resueltas para que una precisión signifique algo. Por
 * debajo de esto se dice explícitamente que no hay datos suficientes en vez
 * de mostrar un porcentaje que el tamaño de muestra no respalda. */
const MINIMO_PARA_PRECISION = 20;

const OPCIONES_POR_PAGINA = [20, 50, 100];

const DECISIONES = [
  "SUBE",
  "BAJA",
  "NO OPERAR",
  "FALTAN DATOS",
  "VALIDACIÓN EN CURSO",
  "MERCADO NO COMPATIBLE",
];

export function Historial() {
  const [decisionFiltro, setDecisionFiltro] = useState("");
  const [mercadoFiltro, setMercadoFiltro] = useState("");
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [porPagina, setPorPagina] = useState(20);
  const [pagina, setPagina] = useState(1);
  const [seleccionada, setSeleccionada] = useState<DecisionHistorialItem | null>(null);

  const { data: historial, isLoading } = useHistorial({
    desde: desde || undefined,
    hasta: hasta || undefined,
    limit: REGISTROS_CARGADOS,
  });
  const { data: metricas } = useMetricas();

  const registros = useMemo(() => historial?.decisiones ?? [], [historial]);

  const filtrados = useMemo(() => {
    const termino = busqueda.trim().toLowerCase();
    const mercado = mercadoFiltro.trim().toLowerCase();
    return registros.filter((item) => {
      if (decisionFiltro && item.codigo !== decisionFiltro) {
        return false;
      }
      if (mercado && !item.mercado.id.toLowerCase().includes(mercado)) {
        return false;
      }
      if (termino) {
        const texto = `${nombreMercadoLegible(item.mercado.pregunta)} ${item.codigo} ${item.mercado.id}`;
        if (!texto.toLowerCase().includes(termino)) {
          return false;
        }
      }
      return true;
    });
  }, [registros, decisionFiltro, mercadoFiltro, busqueda]);

  // Al cambiar cualquier filtro, volver a la primera página: mantenerse en la
  // página 7 de un resultado que ahora tiene 2 páginas dejaría la tabla vacía.
  useEffect(() => {
    setPagina(1);
  }, [decisionFiltro, mercadoFiltro, busqueda, desde, hasta, porPagina]);

  const totalPaginas = Math.max(1, Math.ceil(filtrados.length / porPagina));
  const paginaSegura = Math.min(pagina, totalPaginas);
  const visibles = filtrados.slice((paginaSegura - 1) * porPagina, paginaSegura * porPagina);

  const conteos = useMemo(() => {
    const acumulado: Record<string, number> = {};
    for (const item of registros) {
      acumulado[item.codigo] = (acumulado[item.codigo] ?? 0) + 1;
    }
    return acumulado;
  }, [registros]);

  const resueltas = (metricas?.conteos.acertadas ?? 0) + (metricas?.conteos.incorrectas ?? 0);
  const precisionValida =
    metricas?.precision_senales_porcentaje !== null &&
    metricas?.precision_senales_porcentaje !== undefined &&
    resueltas >= MINIMO_PARA_PRECISION;

  return (
    <main className="contenedor pagina">
      <h1 className="pagina__titulo">{TEXTOS.tituloHistorial}</h1>

      <section className="resumen-historial" aria-label={TEXTOS.tituloHistorial}>
        <MiniTarjeta etiqueta={TEXTOS.totalEvaluaciones} valor={registros.length} />
        <MiniTarjeta etiqueta="SUBE" valor={conteos["SUBE"] ?? 0} tono="success" />
        <MiniTarjeta etiqueta="BAJA" valor={conteos["BAJA"] ?? 0} tono="danger" />
        <MiniTarjeta etiqueta="NO OPERAR" valor={conteos["NO OPERAR"] ?? 0} tono="warning" />
        <MiniTarjeta etiqueta="FALTAN DATOS" valor={conteos["FALTAN DATOS"] ?? 0} tono="warning" />
        <MiniTarjeta etiqueta={TEXTOS.senalesResueltas} valor={resueltas} />
        <MiniTarjeta
          etiqueta={TEXTOS.precision}
          valor={
            precisionValida
              ? formatearPorcentaje(metricas?.precision_senales_porcentaje ?? null)
              : "—"
          }
        />
      </section>
      {!precisionValida && <p className="evaluacion__nota">{TEXTOS.precisionInsuficiente}</p>}

      <Tarjeta titulo={TEXTOS.filtroBusqueda} icono={<IconBuscar />} tituloId="titulo-filtros">
        <div className="filtros">
          <label className="campo">
            {TEXTOS.filtroDecision}
            <select value={decisionFiltro} onChange={(e) => setDecisionFiltro(e.target.value)}>
              <option value="">{TEXTOS.filtroTodas}</option>
              {DECISIONES.map((codigo) => (
                <option key={codigo} value={codigo}>
                  {codigo}
                </option>
              ))}
            </select>
          </label>
          <label className="campo">
            {TEXTOS.filtroMercado}
            <input type="text" value={mercadoFiltro} onChange={(e) => setMercadoFiltro(e.target.value)} />
          </label>
          <label className="campo">
            {TEXTOS.filtroDesde}
            <input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} />
          </label>
          <label className="campo">
            {TEXTOS.filtroHasta}
            <input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} />
          </label>
          <label className="campo">
            {TEXTOS.filtroBusqueda}
            <input
              type="text"
              value={busqueda}
              placeholder={TEXTOS.filtroBusquedaPlaceholder}
              onChange={(e) => setBusqueda(e.target.value)}
            />
          </label>
        </div>
      </Tarjeta>

      <Tarjeta>
        {isLoading && (
          <p className="fila-carga">
            <span className="girador" aria-hidden="true" />
            {TEXTOS.cargandoHistorial}
          </p>
        )}

        {!isLoading && filtrados.length === 0 && (
          <div className="estado-vacio">
            <IconProhibido />
            <p className="estado-vacio__titulo">{TEXTOS.sinRegistros}</p>
          </div>
        )}

        {!isLoading && filtrados.length > 0 && (
          <>
            <div className="tabla-envoltorio">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>{TEXTOS.columnaFecha}</th>
                    <th>{TEXTOS.columnaMercado}</th>
                    <th>{TEXTOS.columnaDecision}</th>
                    <th>{TEXTOS.columnaConfianza}</th>
                    <th>{TEXTOS.columnaCalidad}</th>
                    <th>{TEXTOS.columnaMotor}</th>
                    <th>{TEXTOS.columnaResultado}</th>
                  </tr>
                </thead>
                <tbody>
                  {visibles.map((item, indice) => (
                    <FilaHistorial
                      key={`${item.mercado.id}-${item.fecha}-${indice}`}
                      item={item}
                      seleccionada={seleccionada === item}
                      onSeleccionar={() => setSeleccionada(item)}
                    />
                  ))}
                </tbody>
              </table>
            </div>

            <div className="paginacion">
              <span className="paginacion__total">
                {filtrados.length} {TEXTOS.registros}
              </span>
              <span className="paginacion__grupo">
                <label className="campo" style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  {TEXTOS.porPagina}
                  <select value={porPagina} onChange={(e) => setPorPagina(Number(e.target.value))}>
                    {OPCIONES_POR_PAGINA.map((opcion) => (
                      <option key={opcion} value={opcion}>
                        {opcion}
                      </option>
                    ))}
                  </select>
                </label>
              </span>
              <span className="paginacion__grupo">
                <button
                  type="button"
                  className="boton"
                  onClick={() => setPagina((p) => Math.max(1, p - 1))}
                  disabled={paginaSegura <= 1}
                >
                  {TEXTOS.anterior}
                </button>
                <span className="numero">
                  {TEXTOS.pagina} {paginaSegura} {TEXTOS.de} {totalPaginas}
                </span>
                <button
                  type="button"
                  className="boton"
                  onClick={() => setPagina((p) => Math.min(totalPaginas, p + 1))}
                  disabled={paginaSegura >= totalPaginas}
                >
                  {TEXTOS.siguiente}
                </button>
              </span>
            </div>
          </>
        )}
      </Tarjeta>

      {seleccionada && (
        <PanelDetalles
          titulo={TEXTOS.detalleEvaluacion}
          filas={filasDetalle(seleccionada)}
          onCerrar={() => setSeleccionada(null)}
        />
      )}
    </main>
  );
}

function MiniTarjeta({
  etiqueta,
  valor,
  tono,
}: {
  etiqueta: string;
  valor: number | string;
  tono?: string;
}) {
  return (
    <div className={`mini-tarjeta ${tono ? `tono-${tono}` : ""}`}>
      <p className="mini-tarjeta__valor">{valor}</p>
      <p className="mini-tarjeta__etiqueta">{etiqueta}</p>
    </div>
  );
}

function FilaHistorial({
  item,
  seleccionada,
  onSeleccionar,
}: {
  item: DecisionHistorialItem;
  seleccionada: boolean;
  onSeleccionar: () => void;
}) {
  const confianza = item.probabilidad_estimada_porcentaje ?? item.probabilidad_mercado_porcentaje;
  const registro = obtenerRegistroPorClave(claveEvaluacion(item.mercado.id, item.fecha));

  return (
    <tr
      aria-selected={seleccionada}
      tabIndex={0}
      onClick={onSeleccionar}
      onKeyDown={(evento) => {
        if (evento.key === "Enter" || evento.key === " ") {
          evento.preventDefault();
          onSeleccionar();
        }
      }}
    >
      <td className="tabla__fecha">{formatearFechaHora(item.fecha)}</td>
      <td className="tabla__mercado">{nombreMercadoLegible(item.mercado.pregunta)}</td>
      <td>
        <span className={`insignia tono-${tonoDecision(item.codigo)}`}>{item.codigo}</span>
      </td>
      <td className="tabla__numero">{formatearPorcentaje(confianza)}</td>
      <td>
        {registro ? (
          <span className={`insignia tono-${tonoNivel(registro.calidadDatos)}`}>
            {registro.calidadDatos}
          </span>
        ) : (
          TEXTOS.noDisponible
        )}
      </td>
      <td>{item.motor_origen ?? TEXTOS.noDisponible}</td>
      <td>{item.resultado_oficial ?? TEXTOS.sinResultado}</td>
    </tr>
  );
}

function filasDetalle(item: DecisionHistorialItem): FilaDetalle[] {
  const registro = obtenerRegistroPorClave(claveEvaluacion(item.mercado.id, item.fecha));
  const si = TEXTOS.si;
  const no = TEXTOS.no;

  return [
    { clave: TEXTOS.detalleTituloOriginal, valor: item.mercado.pregunta },
    { clave: TEXTOS.detalleIdentificador, valor: item.mercado.id, mono: true },
    { clave: TEXTOS.detalleMomento, valor: formatearFechaHora(item.fecha) },
    { clave: TEXTOS.columnaDecision, valor: item.codigo },
    {
      clave: TEXTOS.detalleProbabilidadEstimada,
      valor: formatearPorcentaje(item.probabilidad_estimada_porcentaje),
    },
    {
      clave: TEXTOS.probabilidadMercado,
      valor: formatearPorcentaje(item.probabilidad_mercado_porcentaje),
    },
    { clave: TEXTOS.calidadDatos, valor: registro?.calidadDatos ?? TEXTOS.noDisponible },
    { clave: TEXTOS.motor, valor: item.motor_origen ?? TEXTOS.noDisponible },
    { clave: TEXTOS.detalleVersion, valor: item.modelo },
    { clave: TEXTOS.detalleResultadoOficial, valor: item.resultado_oficial ?? TEXTOS.sinResultado },
    { clave: TEXTOS.columnaResultado, valor: item.estado },
    {
      clave: TEXTOS.detalleOperable,
      valor: item.operable === null ? (registro ? (registro.operable ? si : no) : TEXTOS.noDisponible) : item.operable ? si : no,
    },
    {
      clave: TEXTOS.detalleNotificada,
      valor: registro ? (registro.notificado ? si : no) : TEXTOS.noDisponible,
    },
  ];
}
