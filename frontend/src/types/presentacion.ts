/** Espejo en TypeScript del contrato de `DecisionPresentationService`
 * (backend, sección 32). El frontend nunca debe calcular nada a partir de
 * estos campos más allá de darles formato — todo el cálculo ya ocurrió en el
 * backend. */

export interface MercadoPresentacion {
  id: string;
  pregunta: string;
  estado: string;
  cierre: string | null;
  tiempo_restante_segundos: number | null;
}

export interface ResultadoPresentacion {
  codigo: string;
  titulo: string;
  lado_favorecido: string | null;
  resumen: string;
}

export interface ProbabilidadPresentacion {
  estimada_porcentaje: number | null;
  mercado_porcentaje: number | null;
  intervalo_texto: string | null;
}

export interface VentajaPresentacion {
  puntos: number;
  texto: string;
}

export interface NivelConTexto {
  nivel: string;
  texto: string;
}

export interface DecisionPresentacion {
  mercado: MercadoPresentacion;
  resultado: ResultadoPresentacion;
  probabilidad: ProbabilidadPresentacion | null;
  ventaja: VentajaPresentacion | null;
  /** Motor que produjo ESTA decisión: "Motor inicial" o "Modelo campeón". */
  motor_origen: string;
  /** Estado del aprendizaje del sistema en general ("Validación en curso" /
   * "Modelo campeón aprobado"). Es información secundaria: nunca sustituye a
   * `resultado.codigo` como decisión mostrada. */
  aprendizaje_estado: string;
  riesgo: NivelConTexto;
  calidad_datos: NivelConTexto;
  razones: string[];
  actualizado_en: string;
  aviso: string;
}

export interface MercadoResumen {
  id: string;
  pregunta: string;
}

export interface ListaMercados {
  mercados: MercadoResumen[];
  mensaje?: string;
  explicacion?: string;
}
