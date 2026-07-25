/**
 * Diccionario central de textos visibles, todos en español.
 *
 * Ningún componente debe escribir texto de usuario directamente en JSX salvo
 * que provenga de este módulo o de datos ya traducidos por el backend
 * (`DecisionPresentationService`). Esto mantiene la interfaz coherente y
 * permite auditar el idioma en un solo lugar.
 */

export const TEXTOS = {
  // --- Identidad ---
  app: "KalshiGuard",
  lema: "Análisis de mercados de Bitcoin",

  // --- Navegación ---
  inicio: "Inicio",
  historial: "Historial",

  // --- Valores ausentes y estados de carga ---
  noDisponible: "No disponible",
  cargando: "Cargando datos reales del mercado…",
  sinConexionBackend: "No se pudo conectar con el servidor de KalshiGuard.",
  sinMercados: "No hay mercados compatibles en este momento.",
  sinMercadosDetalle:
    "KalshiGuard solo analiza mercados cuyas reglas pueden relacionarse de forma clara con la dirección de Bitcoin.",

  // --- Encabezado ---
  horaActual: "Hora",
  proximaEvaluacion: "Próxima evaluación",
  alertasActivadas: "Alertas activadas",
  alertasSilenciadas: "Alertas silenciadas",
  alertasBloqueadas: "Bloqueadas por el navegador",
  activarAlertas: "Activar sonido y notificaciones del navegador",

  // --- Tarjeta de decisión ---
  activo: "Bitcoin (BTC/USD)",
  tituloDecision: "Análisis para la próxima resolución",
  estadoMercado: "Estado",
  cierre: "Cierra",
  ultimaEvaluacion: "Última evaluación",
  confianza: "Confianza",
  motor: "Motor",
  aprendizaje: "Aprendizaje",
  verDetalles: "Ver detalles",
  avisoRiesgo:
    "Esta herramienta ofrece análisis probabilístico. No garantiza resultados y no ejecuta operaciones.",

  // --- Gráfica y precio ---
  precioBitcoin: "Precio de Bitcoin",
  ultimos15Minutos: "Últimos 15 minutos",
  enVivo: "En vivo",
  datosAtrasados: "Datos atrasados",
  conexionInterrumpida: "Conexión interrumpida",
  graficaCargando: "Cargando precios reales…",
  graficaSinDatos: "Todavía no hay suficiente historial de precios.",
  graficaError: "No se pudo cargar el historial de precios.",

  // --- Resumen del mercado ---
  resumenMercado: "Resumen del mercado",
  precioActual: "Precio actual",
  cambio24h: "Cambio 24 h",
  ultimaActualizacion: "Última actualización",
  cierraEn: "Cierra en",
  binance: "Binance",
  kalshi: "Kalshi",
  conectado: "Conectado",
  desconectado: "Sin conexión",

  // --- Evaluación ---
  riesgo: "Riesgo",
  calidadDatos: "Calidad de datos",
  probabilidadMercado: "Probabilidad del mercado",
  intervaloEstimado: "Intervalo estimado",
  ventaja: "Ventaja estimada",
  ventajaPuntos: "puntos",
  ventajaFavorable: "a favor de operar",
  ventajaDesfavorable: "en contra de operar",

  // --- Kalshi ---
  datosKalshi: "Datos de Kalshi",
  kalshiSinActividad: "Datos de mercado de Kalshi no disponibles o sin actividad suficiente.",
  precioSi: "Precio SÍ",
  precioNo: "Precio NO",
  mejorCompra: "Mejor compra",
  mejorVenta: "Mejor venta",
  diferencial: "Diferencial",
  volumen: "Volumen",
  liquidez: "Liquidez",

  // --- Estado del sistema ---
  estadoSistema: "Estado del sistema",
  datosActualizados: "Datos actualizados",
  motorActivo: "Motor activo",
  si: "Sí",
  no: "No",

  // --- Notificaciones ---
  nuevaEvaluacion: "Nueva evaluación",
  cerrarAviso: "Cerrar aviso",

  // --- Historial ---
  tituloHistorial: "Historial de decisiones",
  totalEvaluaciones: "Evaluaciones",
  senalesResueltas: "Resueltas",
  precision: "Precisión",
  precisionInsuficiente: "Sin datos suficientes para calcular la precisión.",
  filtroDecision: "Decisión",
  filtroMercado: "Mercado",
  filtroDesde: "Desde",
  filtroHasta: "Hasta",
  filtroBusqueda: "Buscar",
  filtroBusquedaPlaceholder: "Buscar en los resultados…",
  filtroTodas: "Todas",
  columnaFecha: "Fecha y hora",
  columnaMercado: "Mercado",
  columnaDecision: "Decisión",
  columnaConfianza: "Confianza",
  columnaCalidad: "Calidad",
  columnaMotor: "Motor",
  columnaResultado: "Resultado",
  sinResultado: "Pendiente",
  sinRegistros: "No hay evaluaciones que coincidan con estos filtros.",
  cargandoHistorial: "Cargando historial…",

  // --- Paginación ---
  porPagina: "Por página",
  anterior: "Anterior",
  siguiente: "Siguiente",
  pagina: "Página",
  de: "de",
  registros: "registros",

  // --- Panel de detalles ---
  detalleEvaluacion: "Detalle de la evaluación",
  detalleTituloOriginal: "Título original",
  detalleIdentificador: "Identificador",
  detalleMomento: "Momento",
  detalleMotivos: "Motivos",
  detalleProbabilidadEstimada: "Probabilidad estimada",
  detalleResultadoOficial: "Resultado oficial",
  detalleOperable: "Operable",
  detalleNotificada: "Notificada",
  detalleVersion: "Versión del modelo",
  cerrarPanel: "Cerrar panel",
} as const;
