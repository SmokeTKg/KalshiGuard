/** Espejo en TypeScript del contrato de `GET /bitcoin/resumen` (backend,
 * `app/api/bitcoin.py`). Todo campo puede ser `null` cuando el dato real
 * todavía no existe — la interfaz debe mostrar "No disponible", nunca
 * inventar un valor. */

export interface PuntoPrecio {
  tiempo: string;
  precio: number;
}

export interface ResumenBitcoin {
  simbolo: string;
  precio_actual: number | null;
  variacion_24h_porcentaje: number | null;
  actualizado_en: string | null;
  serie_precios: PuntoPrecio[];
}
