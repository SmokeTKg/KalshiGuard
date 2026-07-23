import { useState } from "react";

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

  return (
    <main>
      <header>
        <h1>{TEXTOS.tituloHistorial}</h1>
      </header>

      {metricas && (
        <section aria-labelledby="metricas-titulo">
          <h2 id="metricas-titulo">{TEXTOS.tituloMetricas}</h2>
          <p>
            {TEXTOS.tamanoMuestraEtiqueta}: {metricas.tamano_muestra}
          </p>
          {metricas.tamano_muestra > 0 ? (
            <ul>
              <li>
                {TEXTOS.precisionSenalesEtiqueta}:{" "}
                {formatearPorcentaje(metricas.precision_senales_porcentaje)}
              </li>
              <li>
                {TEXTOS.tasaAbstencionEtiqueta}:{" "}
                {formatearPorcentaje(metricas.tasa_abstencion_porcentaje)}
              </li>
              <li>
                {TEXTOS.coberturaEtiqueta}: {formatearPorcentaje(metricas.cobertura_porcentaje)}
              </li>
            </ul>
          ) : (
            <p>{TEXTOS.sinDatosSuficientes}</p>
          )}
          <p>{TEXTOS.avisoMetricas}</p>
        </section>
      )}

      <section aria-labelledby="filtros-titulo">
        <h2 id="filtros-titulo">{TEXTOS.filtroEstadoEtiqueta}</h2>
        <label>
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
        <label>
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
        <label>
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
        <label>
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
      </section>

      <section aria-live="polite">
        {isLoading && <p>{TEXTOS.cargandoHistorial}</p>}

        {historial && historial.decisiones.length === 0 && <p>{TEXTOS.sinRegistrosHistorial}</p>}

        {historial && historial.decisiones.length > 0 && (
          <table>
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
              {historial.decisiones.map((item, indice) => (
                <tr key={`${item.mercado.id}-${item.fecha}-${indice}`}>
                  <td>{new Date(item.fecha).toLocaleString("es")}</td>
                  <td>{item.mercado.pregunta}</td>
                  <td>{item.codigo}</td>
                  <td>{formatearPorcentaje(item.probabilidad_estimada_porcentaje)}</td>
                  <td>{formatearPorcentaje(item.probabilidad_mercado_porcentaje)}</td>
                  <td>{item.resultado_oficial ?? TEXTOS.sinResultadoOficial}</td>
                  <td>{item.estado}</td>
                  <td>{item.modelo}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {historial && historial.decisiones.length >= limite && (
          <button type="button" onClick={() => setLimite((valor) => valor + PAGINA)}>
            {TEXTOS.cargarMas}
          </button>
        )}
      </section>
    </main>
  );
}
