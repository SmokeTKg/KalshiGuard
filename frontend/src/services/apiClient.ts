import type { EstadoSistema } from "../types/estadoSistema";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {}

async function obtenerJson<T>(ruta: string): Promise<T> {
  const respuesta = await fetch(`${BASE_URL}${ruta}`, { method: "GET" });
  if (!respuesta.ok) {
    throw new ApiError(`Error al consultar ${ruta}: ${respuesta.status}`);
  }
  return (await respuesta.json()) as T;
}

export const apiClient = {
  obtenerEstadoSistema: () => obtenerJson<EstadoSistema>("/system/status"),
};
