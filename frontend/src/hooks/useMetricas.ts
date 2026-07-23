import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../services/apiClient";

export function useMetricas(marketId?: string) {
  return useQuery({
    queryKey: ["metricas", marketId ?? "todos"],
    queryFn: () => apiClient.obtenerMetricas(marketId),
  });
}
