# KalshiGuard

> Análisis de solo lectura de mercados de Bitcoin en Kalshi. No ejecuta operaciones.

**Estado actual: Fase 10 de 10 completada — especificación completa.** Este README describe lo que existe hoy. El plan completo está en [`docs/PLAN_DE_IMPLEMENTACION.md`](docs/PLAN_DE_IMPLEMENTACION.md); el informe final de la fase 10 (auditoría) resume el estado real de cada pieza.

## 1. Qué hace KalshiGuard

KalshiGuard analiza datos públicos reales de Kalshi y de Binance (BTCUSDT) para responder, de forma conservadora, si conviene o no operar un mercado de predicción de Bitcoin en Kalshi. El resultado es siempre uno de estos seis estados: **SUBE**, **BAJA**, **NO OPERAR**, **FALTAN DATOS**, **MERCADO NO COMPATIBLE**, **VALIDACIÓN EN CURSO**.

El sistema completo ya se conecta a Kalshi y Binance en vivo (ingesta periódica, ver sección 8), calcula una decisión por mercado cada `DECISION_REFRESH_SECONDS`, resuelve resultados oficiales y evalúa su propia precisión histórica. Sin un modelo campeón promovido todavía (ver sección 11), la pantalla de decisión muestra honestamente `VALIDACIÓN EN CURSO`, nunca un `SUBE`/`BAJA` simulado.

## 2. Qué NO hace

- No crea, modifica ni cancela órdenes.
- No accede a ninguna cuenta privada de Kalshi ni a saldos.
- No maneja dinero.
- No ofrece garantías de resultado. Ver aviso de riesgo más abajo.

## 3. Requisitos

- Python 3.12+
- Node.js 22+ (probado con Node 24)
- Docker y Docker Compose (opcional, para el despliegue completo con PostgreSQL)

## 4. Inicio rápido (sin Docker)

```bash
cp .env.example .env

# Backend
cd backend
python -m venv .venv
./.venv/Scripts/pip install -e ".[dev]" -c requirements-lock.txt   # En Linux/macOS: .venv/bin/pip
./.venv/Scripts/python -m alembic upgrade head
./.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Frontend (en otra terminal)
cd frontend
npm ci
npm run dev
```

Abre `http://localhost:5173`. Ver [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md) para la guía completa.

## 5. Inicio rápido (con Docker)

```bash
cp .env.example .env
docker compose up --build
```

**No verificado en este entorno de desarrollo**: Docker no estaba disponible durante la construcción de este proyecto. Los `Dockerfile` y `docker-compose.yml` se revisaron por inspección (usuario sin privilegios, `.dockerignore`, dependencias fijadas — ver `docs/SEGURIDAD.md`) pero no se ejecutaron. Verificar con un `docker compose up --build` real es el primer paso recomendado en un entorno nuevo.

## 6. Configuración

Ver [`.env.example`](.env.example). Todas las variables se validan al iniciar el backend (`app/config.py`); un valor inválido detiene el arranque con un mensaje claro.

## 7. Cómo ejecutar pruebas

```bash
make test            # backend + frontend
make test-backend
make test-frontend
make audit-read-only # pruebas específicas de solo-lectura
```

Estado actual: 355 pruebas de backend (93 % de cobertura sobre `app/`) y 12 de frontend, todas en verde.

## 8. Cómo ejecutar ingesta / entrenar / resolver resultados

La ingesta, la decisión y la resolución de resultados ya funcionan y arrancan automáticamente junto con el backend (`ENABLE_BACKGROUND_JOBS=true` por defecto): además de las tareas de ingesta (mercados, cotizaciones de Kalshi, ticks y libro de Binance) y `decision_cycle`, una sexta tarea (`outcome_resolution`) busca el resultado oficial de Kalshi para mercados ya cerrados y lo adjunta a las decisiones correspondientes. Para desactivarlas todas:

```bash
# En .env
ENABLE_BACKGROUND_JOBS=false
```

Entrenar modelos (fase 8, controlado manualmente — nunca automático):

```bash
make train-model
# o con opciones:
cd backend && ./.venv/Scripts/python -m scripts.train_model --lookback-hours 96 --limit-markets 2500
```

Construye un conjunto de datos real a partir de mercados de KXBTC ya liquidados, entrena y evalúa una regresión logística calibrada y un `HistGradientBoostingClassifier` retador mediante validación walk-forward, y solo promueve un nuevo campeón si supera los criterios de la sección 24 (ver `docs/VALIDACION_MODELOS.md` y `docs/ENTRENAMIENTO.md`) **y no hay una deriva importante detectada** (fase 9, `docs/DERIVA.md`). Sin un campeón promovido todavía, toda decisión con datos suficientes se queda honestamente en `VALIDACIÓN EN CURSO`.

Revertir el campeón vigente a una versión anterior ya registrada (fase 9, manual — nunca automático):

```bash
make rollback-model  # lista el historial de modelos
cd backend && ./.venv/Scripts/python -m scripts.rollback_model --to <version>
```

## 9. Cómo interpretar los estados

Ver sección 6 de [`docs/PLAN_DE_IMPLEMENTACION.md`](docs/PLAN_DE_IMPLEMENTACION.md), [`docs/MODELO_DE_DECISION.md`](docs/MODELO_DE_DECISION.md) y `docs/GLOSARIO.md`.

## 10. Cómo comprobar solo lectura

```bash
make audit-read-only
```

Esto ejecuta `backend/tests/test_read_only_guard.py`, que:
1. Verifica que `ReadOnlyHttpClient` y `ReadOnlyWebSocketClient` rechacen métodos de escritura.
2. Recorre todo el código del backend (`app/` y `scripts/`) en busca de verbos de escritura HTTP/WebSocket cerca de referencias a Kalshi o Binance.
3. Verifica que `KalshiClient` no tenga ningún método de libro de órdenes (ese endpoint exige autenticación; ver `docs/FUENTES_DE_DATOS.md`).

Resultado: **APROBADA** — ver el detalle completo en `docs/AUDITORIA_SOLO_LECTURA.md`.

## 11. Cómo comprobar la interfaz en español

```bash
cd backend
./.venv/Scripts/python -m scripts.verificar_interfaz_espanol
```

Escanea literales de cadena y texto JSX (nunca identificadores de código) en busca de los términos en inglés de la sección 47, con excepciones documentadas. Complementa las pruebas de DOM renderizado (`frontend/src/tests/*.test.tsx`). Detalle completo en `docs/INTERFAZ_EN_ESPAÑOL.md`.

## 12. Limitaciones actuales

- Kalshi no expone el libro de órdenes completo ni WebSocket sin autenticación; KalshiGuard usa solo el mejor bid/ask público. Ver `docs/LIMITACIONES.md`.
- El libro de órdenes de Binance se resincroniza por REST cada `BINANCE_ORDERBOOK_REFRESH_SECONDS` en vez de mantener una conexión WebSocket continua dentro del proceso (el cliente WebSocket existe y está probado, ver `docs/ARQUITECTURA.md`).
- El registro de modelos ya existe (fase 8) pero la promoción a campeón depende de que un candidato supere los criterios de la sección 24 frente a datos reales; la única ejecución real hasta ahora no acumuló suficiente historial de resultados. Hasta que eso ocurra, la pantalla de decisión sigue mostrando honestamente `VALIDACIÓN EN CURSO` (nunca `SUBE`/`BAJA`), y las métricas de calibración del historial (Brier, pérdida logarítmica, error de calibración) siguen siendo `None` sobre datos reales.
- El conjunto de entrenamiento no puede reconstruir variables derivadas de un libro de órdenes (Kalshi ni Binance exponen su historial por API pública) — el modelo entrenado usa un subconjunto documentado de variables (`docs/VALIDACION_MODELOS.md`), no el vector completo que usa una decisión en vivo.
- La detección de deriva (fase 9) observa cuatro de las once señales de la sección 25 (calibración, tasa de abstención, calidad de datos, frecuencia de mercados); distribución de variables, volatilidad, liquidez, diferenciales, dispersión entre modelos y latencia no se implementan todavía como señales formales — ver `docs/DERIVA.md`.
- `data_quality_events` (sección 14.14): la tabla y el repositorio existen desde la fase 4, pero no están conectados — `DataQualityService` persiste su diagnóstico como parte de cada decisión, no como incidentes abiertos/cerrados independientes. Ver `docs/LIMITACIONES.md`.
- Docker no se ha probado en este entorno (revisado solo por inspección estática).

## 12. Solución de problemas

- **El backend no arranca**: revisa que `.env` exista y que los valores numéricos sean válidos; `app/config.py` falla con un mensaje explícito.
- **El frontend no puede conectarse**: confirma que el backend esté corriendo en `http://localhost:8000` y que `CORS_ALLOWED_ORIGINS` incluya `http://localhost:5173`.

## 13. Arquitectura resumida

Monorepositorio con `backend/` (FastAPI + SQLAlchemy 2 + Alembic) y `frontend/` (React + TypeScript + Vite + TanStack Query). Detalle completo en `docs/PLAN_DE_IMPLEMENTACION.md`; `docs/ARQUITECTURA.md` se ampliará a medida que se agreguen los servicios de dominio.

## 14. Aviso de riesgo

> Esta herramienta ofrece análisis probabilístico. No garantiza resultados y no ejecuta operaciones.
