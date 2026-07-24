/** Espejo en TypeScript del contrato de `GET /kalshi/resumen` (backend,
 * `app/api/kalshi.py`). Todo campo puede ser `null` cuando el dato real
 * todavía no existe — la interfaz debe mostrar "No disponible", nunca
 * inventar un valor. */

export interface ResumenKalshi {
  disponible: boolean;
  mercado_id?: string;
  estado?: string;
  precio_yes?: number | null;
  precio_no?: number | null;
  mejor_compra?: number | null;
  mejor_venta?: number | null;
  diferencial?: number | null;
  volumen?: number | null;
  liquidez?: number | null;
  actualizado_en?: string | null;
  tiempo_restante_segundos?: number | null;
}
