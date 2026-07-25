/** Espejo en TypeScript del contrato de `GET /decisions/history` y
 * `GET /decisions/metrics` (backend, sección 38). Todo el cálculo ya ocurrió
 * en el backend; el frontend solo da formato. */

import type { MercadoResumen } from "./presentacion";

export interface DecisionHistorialItem {
  fecha: string;
  mercado: MercadoResumen;
  codigo: string;
  probabilidad_estimada_porcentaje: number | null;
  probabilidad_mercado_porcentaje: number | null;
  resultado_oficial: string | null;
  estado: string;
  modelo: string;
  /** "Motor inicial" o "Modelo campeón" (`null` en filas anteriores a que el
   * backend registrara el origen). */
  motor_origen: string | null;
  operable: boolean | null;
}

export interface Historial {
  decisiones: DecisionHistorialItem[];
  mensaje?: string;
}

export interface FiltrosHistorial {
  marketId?: string;
  estado?: "PENDIENTE" | "ACERTADA" | "INCORRECTA" | "ABSTENCION";
  desde?: string;
  hasta?: string;
  limit?: number;
  offset?: number;
}

export interface ConteosMetricas {
  acertadas: number;
  incorrectas: number;
  abstenciones: number;
}

export interface CalibracionMetricas {
  tamano_muestra: number;
  brier_score: number | null;
  perdida_logaritmica: number | null;
  error_calibracion: number | null;
}

export interface MetricasEvaluacion {
  tamano_muestra: number;
  conteos: ConteosMetricas;
  precision_senales_porcentaje: number | null;
  tasa_abstencion_porcentaje: number | null;
  cobertura_porcentaje: number | null;
  calibracion: CalibracionMetricas;
  mensaje?: string;
}
