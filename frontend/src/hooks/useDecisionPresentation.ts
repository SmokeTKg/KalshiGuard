import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../services/apiClient";

export function useDecisionPresentation(marketId?: string) {
  return useQuery({
    queryKey: ["decision-presentation", marketId ?? "default"],
    queryFn: () => apiClient.obtenerDecisionMasReciente(marketId),
    refetchInterval: 15_000,
    retry: 2,
  });
}
