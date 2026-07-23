# KalshiGuard

> Análisis de solo lectura de mercados de Bitcoin en Kalshi. No ejecuta operaciones.

**Estado actual: Fase 5 de 10 completada.** Este README describe lo que existe hoy y se actualizará al final de cada fase. El plan completo está en [`docs/PLAN_DE_IMPLEMENTACION.md`](docs/PLAN_DE_IMPLEMENTACION.md).

## 1. Qué hace KalshiGuard

KalshiGuard analizará datos públicos reales de Kalshi y de Binance (BTCUSDT) para responder, de forma conservadora, si conviene o no operar un mercado de predicción de Bitcoin en Kalshi. El resultado será siempre uno de estos seis estados: **SUBE**, **BAJA**, **NO OPERAR**, **FALTAN DATOS**, **MERCADO NO COMPATIBLE**, **VALIDACIÓN EN CURSO**.

Hoy (fin de fase 1), el sistema todavía no se conecta a Kalshi ni a Binance. Existe el esqueleto ejecutable de la aplicación: un backend que responde con `VALIDACIÓN EN CURSO` de forma honesta porque aún no hay ingesta real, y un frontend en español que consume ese estado.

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
./.venv/Scripts/pip install -e ".[dev]"   # En Linux/macOS: .venv/bin/pip
./.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Frontend (en otra terminal)
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173`.

## 5. Inicio rápido (con Docker)

```bash
cp .env.example .env
docker compose up --build
```

**No verificado en este entorno de desarrollo**: Docker no estaba disponible durante la construcción de esta fase. Los `Dockerfile` y `docker-compose.yml` se revisaron por inspección pero no se ejecutaron. Se verificarán en cuanto haya un entorno con Docker disponible.

## 6. Configuración

Ver [`.env.example`](.env.example). Todas las variables se validan al iniciar el backend (`app/config.py`); un valor inválido detiene el arranque con un mensaje claro.

## 7. Cómo ejecutar pruebas

```bash
make test            # backend + frontend
make test-backend
make test-frontend
make audit-read-only # pruebas específicas de solo-lectura
```

Estado actual: 11 pruebas de backend y 2 de frontend, todas en verde.

## 8. Cómo ejecutar ingesta / entrenar / resolver resultados

La ingesta ya funciona y arranca automáticamente junto con el backend (`ENABLE_BACKGROUND_JOBS=true` por defecto): cuatro tareas periódicas descubren mercados de Bitcoin en Kalshi, guardan sus cotizaciones, y mantienen actualizados los ticks y el libro de órdenes local de BTCUSDT en Binance. Para desactivarla:

```bash
# En .env
ENABLE_BACKGROUND_JOBS=false
```

Entrenar modelos y resolver resultados: todavía no implementado (fases 7 y 8). Este README se actualizará cuando existan esos comandos.

## 9. Cómo interpretar los estados

Ver sección 6 de [`docs/PLAN_DE_IMPLEMENTACION.md`](docs/PLAN_DE_IMPLEMENTACION.md) y, una vez existan, `docs/MODELO_DE_DECISION.md` y `docs/GLOSARIO.md`.

## 10. Cómo comprobar solo lectura

```bash
make audit-read-only
```

Esto ejecuta `backend/tests/test_read_only_guard.py`, que:
1. Verifica que `ReadOnlyHttpClient` y `ReadOnlyWebSocketClient` rechacen métodos de escritura.
2. Recorre todo el código del backend en busca de verbos de escritura HTTP/WebSocket cerca de referencias a Kalshi o Binance.
3. Verifica que `KalshiClient` no tenga ningún método de libro de órdenes (ese endpoint exige autenticación; ver `docs/FUENTES_DE_DATOS.md`).

## 11. Limitaciones actuales

- Kalshi no expone el libro de órdenes completo ni WebSocket sin autenticación; KalshiGuard usa solo el mejor bid/ask público. Ver `docs/LIMITACIONES.md`.
- El libro de órdenes de Binance se resincroniza por REST cada `BINANCE_ORDERBOOK_REFRESH_SECONDS` en vez de mantener una conexión WebSocket continua dentro del proceso (el cliente WebSocket existe y está probado, ver `docs/ARQUITECTURA.md`).
- No hay modelo entrenado; cualquier futura pantalla de decisión mostrará `VALIDACIÓN EN CURSO` hasta que existan mercados resueltos.
- Docker no se ha probado en este entorno.
- La mayoría de los documentos listados en la especificación original (`docs/VARIABLES.md`, `docs/CALIBRACION.md`, `docs/DERIVA.md`, etc.) todavía no existen porque documentarían funcionalidad que aún no se construyó. Se crearán en la fase correspondiente para que la documentación siempre describa código real.

## 12. Solución de problemas

- **El backend no arranca**: revisa que `.env` exista y que los valores numéricos sean válidos; `app/config.py` falla con un mensaje explícito.
- **El frontend no puede conectarse**: confirma que el backend esté corriendo en `http://localhost:8000` y que `CORS_ALLOWED_ORIGINS` incluya `http://localhost:5173`.

## 13. Arquitectura resumida

Monorepositorio con `backend/` (FastAPI + SQLAlchemy 2 + Alembic) y `frontend/` (React + TypeScript + Vite + TanStack Query). Detalle completo en `docs/PLAN_DE_IMPLEMENTACION.md`; `docs/ARQUITECTURA.md` se ampliará a medida que se agreguen los servicios de dominio.

## 14. Aviso de riesgo

> Esta herramienta ofrece análisis probabilístico. No garantiza resultados y no ejecuta operaciones.
