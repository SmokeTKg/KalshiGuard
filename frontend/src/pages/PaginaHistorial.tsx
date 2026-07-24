import { useMemo, useState } from "react";

import { Card } from "../components/Card";
import { EstadoBadge } from "../components/EstadoBadge";
import { NivelBadge } from "../components/NivelBadge";
import { ProbabilityBar } from "../components/ProbabilityBar";
import { IconHistoryClock, IconSearch } from "../components/icons";
import { TEXTOS } from "../content/textos";
import { useHistorial } from "../hooks/useHistorial";
import { useMetricas } from "../hooks/useMetricas";
import type { FiltrosHistorial } from "../types/historial";

const PAGINA = 20;

function formatearPorcentaje(valor: number | null): string {
  return valor === null ? "—" : `${valor} %`;
}

export function PaginaHistorial() {
  const [estado, setEstado] = useState<FiltrosHistorial["estado"] | "">("");
  const [marketId, setMarketId] = useState("");
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [limite, setLimite] = useState(PAGINA);

  const filtros: FiltrosHistorial = {
    estado: estado || undefined,
    marketId: marketId || undefined,
    desde: desde || undefined,
    hasta: hasta || undefined,
    limit: limite,
  };

  const { data: historial, isLoading } = useHistorial(filtros);
  const { data: metricas } = useMetricas(marketId || undefined);

  // La búsqueda es un filtro adicional del lado del cliente sobre la página
  // ya obtenida (el backend solo filtra por ID exacto de mercado, sección 38)
  // — no cambia ningún contrato ni endpoint, solo afina lo que ya llegó.
  const decisionesFiltradas = useMemo(() => {
    if (!historial) {
      return [];
    }
    const termino = busqueda.trim().toLowerCase();
    if (!termino) {
      return historial.decisiones;
    }
    return historial.decisiones.filter((item) =>
      item.mercado.pregunta.toLowerCase().includes(termino),
    );
  }, [historial, busqueda]);

  return (
    <main className="page">
      <div className="page-title-row">
        <h1 className="page-title">{TEXTOS.tituloHistorial}</h1>
      </div>

      {metricas && (
        <Card eyebrow={TEXTOS.tituloMetricas} icon={<IconHistoryClock />} ariaLabelledBy="metricas-titulo">
          <p className="metric-label">
            {TEXTOS.tamanoMuestraEtiqueta}: {metricas.tamano_muestra}
          </p>

          {metricas.tamano_muestra > 0 ? (
            <div className="card-grid card-grid--metrics" style={{ marginTop: 14 }}>
              <div className="metric-block">
                <p className="metric-label">
                  {TEXTOS.precisionSenalesEtiqueta}: {formatearPorcentaje(metricas.precision_senales_porcentaje)}
                </p>
                {metricas.precision_senales_porcentaje !== null && (
                  <ProbabilityBar porcentaje={metricas.precision_senales_porcentaje} />
                )}
              </div>
              <div className="metric-block">
                <p className="metric-label">
                  {TEXTOS.tasaAbstencionEtiqueta}: {formatearPorcentaje(metricas.tasa_abstencion_porcentaje)}
                </p>
                {metricas.tasa_abstencion_porcentaje !== null && (
                  <ProbabilityBar porcentaje={metricas.tasa_abstencion_porcentaje} color="neutral" />
                )}
              </div>
              <div className="metric-block">
                <p className="metric-label">
                  {TEXTOS.coberturaEtiqueta}: {formatearPorcentaje(metricas.cobertura_porcentaje)}
                </p>
                {metricas.cobertura_porcentaje !== null && (
                  <ProbabilityBar porcentaje={metricas.cobertura_porcentaje} color="neutral" />
                )}
              </div>
            </div>
          ) : (
            <p className="card-body-text">{TEXTOS.sinDatosSuficientes}</p>
          )}
          <p className="metrics-note">{TEXTOS.avisoMetricas}</p>
        </Card>
      )}

      <Card eyebrow={TEXTOS.filtroEstadoEtiqueta} icon={<IconSearch />} ariaLabelledBy="filtros-titulo">
        <div className="filter-bar">
          <label className="field field--search">
            {TEXTOS.busquedaEtiqueta}
            <span className="field__input-icon">
              <IconSearch />
              <input
                type="text"
                placeholder={TEXTOS.busquedaPlaceholder}
                value={busqueda}
                onChange={(evento) => setBusqueda(evento.target.value)}
              />
            </span>
          </label>
          <label className="field">
            {TEXTOS.filtroEstadoEtiqueta}
            <select
              value={estado}
              onChange={(evento) => {
                setEstado(evento.target.value as FiltrosHistorial["estado"] | "");
                setLimite(PAGINA);
              }}
            >
              <option value="">{TEXTOS.filtroEstadoTodos}</option>
              <option value="PENDIENTE">{TEXTOS.filtroEstadoPendiente}</option>
              <option value="ACERTADA">{TEXTOS.filtroEstadoAcertada}</option>
              <option value="INCORRECTA">{TEXTOS.filtroEstadoIncorrecta}</option>
              <option value="ABSTENCION">{TEXTOS.filtroEstadoAbstencion}</option>
            </select>
          </label>
          <label className="field">
            {TEXTOS.filtroMercadoEtiqueta}
            <input
              type="text"
              value={marketId}
              onChange={(evento) => {
                setMarketId(evento.target.value);
                setLimite(PAGINA);
              }}
            />
          </label>
          <label className="field">
            {TEXTOS.filtroDesdeEtiqueta}
            <input
              type="date"
              value={desde}
              onChange={(evento) => {
                setDesde(evento.target.value);
                setLimite(PAGINA);
              }}
            />
          </label>
          <label className="field">
            {TEXTOS.filtroHastaEtiqueta}
            <input
              type="date"
              value={hasta}
              onChange={(evento) => {
                setHasta(evento.target.value);
                setLimite(PAGINA);
              }}
            />
          </label>
        </div>
      </Card>

      <section aria-live="polite" className="page-section">
        {isLoading && (
          <Card>
            <div className="loading-row">
              <span className="spinner" aria-hidden="true" />
              <p>{TEXTOS.cargandoHistorial}</p>
            </div>
          </Card>
        )}

        {historial && decisionesFiltradas.length === 0 && (
          <Card>
            <div className="empty-state">
              <IconSearch />
              <p className="empty-state__title">{TEXTOS.sinRegistrosHistorial}</p>
            </div>
          </Card>
        )}

        {historial && decisionesFiltradas.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>{TEXTOS.columnaFecha}</th>
                  <th>{TEXTOS.columnaMercado}</th>
                  <th>{TEXTOS.columnaDecision}</th>
                  <th>{TEXTOS.columnaProbabilidadEstimada}</th>
                  <th>{TEXTOS.columnaProbabilidadMercado}</th>
                  <th>{TEXTOS.columnaResultadoOficial}</th>
                  <th>{TEXTOS.columnaEstado}</th>
                  <th>{TEXTOS.columnaModelo}</th>
                </tr>
              </thead>
              <tbody>
                {decisionesFiltradas.map((item, indice) => (
                  <tr key={`${item.mercado.id}-${item.fecha}-${indice}`}>
                    <td>{new Date(item.fecha).toLocaleString("es")}</td>
                    <td>{item.mercado.pregunta}</td>
                    <td>
                      <EstadoBadge codigo={item.codigo} />
                    </td>
                    <td className="numeric">
                      {formatearPorcentaje(item.probabilidad_estimada_porcentaje)}
                    </td>
                    <td className="numeric">
                      {formatearPorcentaje(item.probabilidad_mercado_porcentaje)}
                    </td>
                    <td title={item.resultado_oficial ?? TEXTOS.sinResultadoOficial}>
                      {item.resultado_oficial ?? TEXTOS.sinResultadoOficial}
                    </td>
                    <td>
                      <NivelBadge nivel={item.estado} />
                    </td>
                    <td title={item.modelo}>{item.modelo}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {historial && historial.decisiones.length >= limite && (
          <button
            type="button"
            className="load-more"
            onClick={() => setLimite((valor) => valor + PAGINA)}
          >
            {TEXTOS.cargarMas}
          </button>
        )}
      </section>
    </main>
  );
}
