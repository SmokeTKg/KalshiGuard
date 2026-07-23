/**
 * Diccionario central de textos visibles en español (sección 34 del megaprompt).
 * Ningún componente debe escribir texto de usuario directamente en JSX salvo que
 * provenga de este módulo o de datos ya traducidos por el backend
 * (DecisionPresentationService). Esto permite una prueba automática que recorra
 * el árbol renderizado y detecte términos en inglés no autorizados.
 */

export const TEXTOS = {
  nombreApp: "KalshiGuard",
  subtitulo: "Análisis de mercados de Bitcoin",
  avisoRiesgo:
    "Esta herramienta ofrece análisis probabilístico. No garantiza resultados y no ejecuta operaciones.",
  cargandoMercado: "Cargando datos reales del mercado…",
  sinDecision: "Todavía no hay una decisión disponible.",
  sinConexionBackend: "No se pudo conectar con el servidor de KalshiGuard.",
  sinMercadosCompatibles: "No hay mercados compatibles disponibles en este momento.",
  explicacionSinMercados:
    "KalshiGuard solo analiza mercados cuyas reglas pueden relacionarse de forma clara con la dirección de Bitcoin.",
  estadoSistema: "Estado del sistema",
  kalshiConectado: "Kalshi conectado",
  binanceConectado: "Binance conectado",
  datosActualizados: "Datos actualizados",
  ultimaActualizacion: "Última actualización",
  estadoMercadoEtiqueta: "Estado",
  cierreMercadoEtiqueta: "Cierra",
  favoreceEnEsteMercado: "En este mercado favorece",
  tituloProbabilidad: "Probabilidad",
  probabilidadEstimadaEtiqueta: "Probabilidad estimada",
  probabilidadMercadoEtiqueta: "Probabilidad del mercado",
  intervaloEstimadoEtiqueta: "Intervalo estimado",
  tituloVentaja: "Ventaja",
  tituloRiesgoPrefijo: "Riesgo",
  tituloCalidadPrefijo: "Calidad de datos",
  verPorQue: "Ver por qué",
} as const;
