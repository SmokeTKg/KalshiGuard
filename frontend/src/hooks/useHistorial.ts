import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../services/apiClient";
import type { FiltrosHistorial } from "../types/historial";

export function useHistorial(filtros: FiltrosHistorial) {
  return useQuery({
    queryKey: ["historial", filtros],
    queryFn: () => apiClient.obtenerHistorial(filtros),
  });
}
