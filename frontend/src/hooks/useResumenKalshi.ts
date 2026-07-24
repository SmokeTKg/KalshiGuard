import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../services/apiClient";

/** El backend solo actualiza estas cotizaciones cada `market_refresh_seconds`
 * (60 s por defecto) — sondear más seguido no traería datos más frescos, así
 * que 20 s es la mayor frecuencia segura para notar un cambio pronto sin
 * exceder al backend. */
export function useResumenKalshi(marketId?: string) {
  return useQuery({
    queryKey: ["resumen-kalshi", marketId ?? null],
    queryFn: () => apiClient.obtenerResumenKalshi(marketId),
    refetchInterval: 20_000,
    retry: 2,
  });
}
