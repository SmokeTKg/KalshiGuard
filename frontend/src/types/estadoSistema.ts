export interface EstadoSistema {
  kalshi_conectado: boolean;
  binance_conectado: boolean;
  datos_actualizados: boolean;
  modelo: string;
  deriva: string;
  ultima_actualizacion: string | null;
  nota?: string;
}
