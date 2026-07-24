import type { ResumenBitcoin } from "../types/bitcoin";
import type { EstadoSistema } from "../types/estadoSistema";
import type { FiltrosHistorial, Historial, MetricasEvaluacion } from "../types/historial";
import type { ResumenKalshi } from "../types/kalshi";
import type { DecisionPresentacion, ListaMercados } from "../types/presentacion";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {}

async function obtenerJson<T>(ruta: string): Promise<T> {
  const respuesta = await fetch(`${BASE_URL}${ruta}`, { method: "GET" });
  if (!respuesta.ok) {
    throw new ApiError(`Error al consultar ${ruta}: ${respuesta.status}`);
  }
  return (await respuesta.json()) as T;
}

function construirQuery(params: Record<string, string | number | undefined>): string {
  const query = new URLSearchParams();
  for (const [clave, valor] of Object.entries(params)) {
    if (valor !== undefined) {
      query.set(clave, String(valor));
    }
  }
  const texto = query.toString();
  return texto ? `?${texto}` : "";
}

export const apiClient = {
  obtenerEstadoSistema: () => obtenerJson<EstadoSistema>("/system/status"),
  obtenerResumenBitcoin: () => obtenerJson<ResumenBitcoin>("/bitcoin/resumen"),
  obtenerResumenKalshi: (marketId?: string) =>
    obtenerJson<ResumenKalshi>(
      marketId ? `/kalshi/resumen?market_id=${encodeURIComponent(marketId)}` : "/kalshi/resumen",
    ),
  obtenerMercados: () => obtenerJson<ListaMercados>("/markets"),
  obtenerDecisionMasReciente: (marketId?: string) =>
    obtenerJson<DecisionPresentacion>(
      marketId ? `/decisions/latest?market_id=${encodeURIComponent(marketId)}` : "/decisions/latest",
    ),
  obtenerHistorial: (filtros: FiltrosHistorial = {}) =>
    obtenerJson<Historial>(
      `/decisions/history${construirQuery({
        market_id: filtros.marketId,
        estado: filtros.estado,
        desde: filtros.desde,
        hasta: filtros.hasta,
        limit: filtros.limit,
        offset: filtros.offset,
      })}`,
    ),
  obtenerMetricas: (marketId?: string) =>
    obtenerJson<MetricasEvaluacion>(`/decisions/metrics${construirQuery({ market_id: marketId })}`),
};
