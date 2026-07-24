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
  estadoDeriva: "Estado del modelo frente a lo habitual",
  ultimaActualizacion: "Última actualización",
  estadoMercadoEtiqueta: "Estado",
  cierreMercadoEtiqueta: "Cierra",
  favoreceEnEsteMercado: "En este mercado favorece",

  // Precio de Bitcoin (GET /bitcoin/resumen + stream en vivo de Binance)
  precioActualEtiqueta: "Precio de Bitcoin",
  cambio24hEtiqueta: "Cambio 24 h",
  graficoPrecioTitulo: "Precio de Bitcoin",
  graficoSinDatosSuficientes: "Historial de precios insuficiente todavía",
  graficoCargando: "Cargando precios reales…",
  graficoError: "No se pudo cargar el historial de precios.",
  graficoRangoEtiqueta: "Últimos 15 min",
  horaActualEtiqueta: "Hora actual",
  tiempoRestanteEtiqueta: "Cierra en",
  enVivoEtiqueta: "En vivo",
  conexionInterrumpidaEtiqueta: "Conexión interrumpida",
  datosNoDisponiblesEtiqueta: "Datos no disponibles",
  datosAtrasadosEtiqueta: "Datos atrasados",
  actualizadoEtiqueta: "Actualizado",
  panelMercadoEtiqueta: "Resumen del mercado",
  antiguedadEtiqueta: "Antigüedad",
  haceInstantesEtiqueta: "hace instantes",

  // Datos de Kalshi (GET /kalshi/resumen)
  tituloDatosKalshi: "Datos de Kalshi",
  kalshiSinDatos: "Todavía no hay una cotización de Kalshi para este mercado.",
  kalshiPrecioYesEtiqueta: "Precio SÍ",
  kalshiPrecioNoEtiqueta: "Precio NO",
  kalshiMejorCompraEtiqueta: "Mejor compra",
  kalshiMejorVentaEtiqueta: "Mejor venta",
  kalshiDiferencialEtiqueta: "Diferencial",
  kalshiVolumenEtiqueta: "Volumen",
  kalshiLiquidezEtiqueta: "Liquidez",
  tituloAnalisisEtiqueta: "Bitcoin (BTC/USD)",
  tituloAnalisisDescripcion: "Análisis para la próxima resolución",
  tituloProbabilidad: "Probabilidad",
  probabilidadEstimadaEtiqueta: "Probabilidad estimada",
  probabilidadMercadoEtiqueta: "Probabilidad del mercado",
  probabilidadResumenEtiqueta: "Probabilidad",
  intervaloEstimadoEtiqueta: "Intervalo estimado",
  tituloVentaja: "Ventaja",
  tituloRiesgoPrefijo: "Riesgo",
  tituloCalidadPrefijo: "Calidad de datos",
  verPorQue: "Ver por qué",

  // Programación de la evaluación (una señal cada 15 minutos)
  noDisponible: "No disponible",
  ultimaEvaluacion: "Última evaluación",
  proximaEvaluacion: "Próxima evaluación en",
  evaluacionExplicacion:
    "La señal se recalcula automáticamente cada 15 minutos, un minuto antes del cierre de cada intervalo. Entre una evaluación y la siguiente se muestra la última decisión emitida.",

  // Sistema de alertas (nueva evaluación, sonido, notificaciones)
  nuevaEvaluacionEtiqueta: "Nueva evaluación",
  cerrarAlertaEtiqueta: "Cerrar aviso",
  ventanaEsperadaEtiqueta: "Próxima ventana",
  minutoEtiqueta: "minuto",
  alertasActivadasEtiqueta: "Alertas activadas",
  alertasSilenciadasEtiqueta: "Alertas silenciadas",
  alertasBloqueadasEtiqueta: "Bloqueadas por el navegador",
  activarAlertasTitulo: "Activar sonido y notificaciones",

  // Navegación
  navInicio: "Inicio",
  navHistorial: "Historial",

  // Página de historial (sección 38)
  tituloHistorial: "Historial de decisiones",
  columnaFecha: "Fecha",
  columnaMercado: "Mercado",
  columnaDecision: "Decisión",
  columnaProbabilidadEstimada: "Probabilidad estimada",
  columnaProbabilidadMercado: "Probabilidad del mercado",
  columnaResultadoOficial: "Resultado oficial",
  columnaEstado: "Estado",
  columnaModelo: "Modelo",
  columnaCalidadDatos: "Calidad de datos",
  columnaOperable: "Operable",
  columnaNotificado: "Notificado",
  noAplicaEtiqueta: "No aplica",
  filtroEstadoEtiqueta: "Estado",
  filtroEstadoTodos: "Todos",
  filtroEstadoPendiente: "Pendiente",
  filtroEstadoAcertada: "Acertada",
  filtroEstadoIncorrecta: "Incorrecta",
  filtroEstadoAbstencion: "Abstención",
  filtroDesdeEtiqueta: "Desde",
  filtroHastaEtiqueta: "Hasta",
  filtroMercadoEtiqueta: "Mercado (ID)",
  busquedaEtiqueta: "Buscar por pregunta",
  busquedaPlaceholder: "Buscar en los resultados mostrados…",
  sinResultadoOficial: "Sin resultado todavía",
  sinRegistrosHistorial: "No hay decisiones que coincidan con estos filtros.",
  cargandoHistorial: "Cargando historial…",
  cargarMas: "Cargar más",

  // Métricas de evaluación (sección 14.13 y 38)
  tituloMetricas: "Métricas de evaluación",
  tamanoMuestraEtiqueta: "Tamaño de muestra",
  precisionSenalesEtiqueta: "Precisión de señales",
  tasaAbstencionEtiqueta: "Tasa de abstención",
  coberturaEtiqueta: "Cobertura",
  sinDatosSuficientes: "Sin datos suficientes todavía",
  avisoMetricas:
    "Estas métricas se muestran siempre junto con el tamaño de muestra que las respalda. Con pocas observaciones no son representativas.",
} as const;
