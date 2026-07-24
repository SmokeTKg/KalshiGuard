export interface EstadoSistema {
  kalshi_conectado: boolean;
  binance_conectado: boolean;
  datos_actualizados: boolean;
  modelo: string;
  deriva: string;
  ultima_actualizacion: string | null;
  /** Minutos de cada hora en los que se recalcula la señal (14, 29, 44, 59 por
   * defecto). El contador de la próxima evaluación se deriva de aquí, no de un
   * valor fijo en el frontend. */
  evaluacion_minutos?: number[];
  nota?: string;
}
