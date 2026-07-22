import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../services/apiClient";

export function useEstadoSistema() {
  return useQuery({
    queryKey: ["estado-sistema"],
    queryFn: apiClient.obtenerEstadoSistema,
    refetchInterval: 15_000,
    retry: 2,
  });
}
