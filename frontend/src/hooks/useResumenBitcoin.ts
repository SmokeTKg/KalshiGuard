import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../services/apiClient";

export function useResumenBitcoin() {
  return useQuery({
    queryKey: ["resumen-bitcoin"],
    queryFn: apiClient.obtenerResumenBitcoin,
    refetchInterval: 15_000,
    retry: 2,
  });
}
