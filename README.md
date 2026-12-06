# KalshiGuard

**[Español](#español) · [English](#english)**

Análisis probabilístico y **de solo lectura** de mercados de Bitcoin en Kalshi.
*Read-only probabilistic analysis of Bitcoin markets on Kalshi.*

---

# Español

KalshiGuard toma datos públicos reales de Kalshi y Binance (BTCUSDT) y responde, de forma conservadora, si un mercado de predicción de Bitcoin conviene o no. El resultado siempre es uno de seis estados: **SUBE**, **BAJA**, **NO OPERAR**, **FALTAN DATOS**, **MERCADO NO COMPATIBLE** o **VALIDACIÓN EN CURSO**. Mientras no haya un modelo validado, muestra honestamente «VALIDACIÓN EN CURSO» en lugar de inventar un SUBE/BAJA.

**Lo que NO hace:** no crea, modifica ni cancela órdenes; no accede a cuentas privadas ni saldos; no maneja dinero; no promete resultados.

## Aspectos técnicos destacados

- **Solo lectura garantizada por pruebas:** una prueba automática (`test_read_only_guard.py`) falla si el código intenta algo que no sea una consulta pública.
- **Intérprete de mercados:** convierte el texto libre de cada mercado de Kalshi en una estructura normalizada (dirección, umbral, horizonte) para no depender de texto suelto.
- **Calidad de datos y deriva:** valida los datos que llegan y detecta cuando el modelo deja de ser confiable.
- **Modelos calibrados** (scikit-learn) con validación *walk-forward* y un registro campeón/retador; la decisión final la toma un motor determinista y auditable.
- **Interfaz 100 % en español**, verificada por un script en CI.
- **Pruebas:** 355 de backend (93 % de cobertura) y 12 de frontend; análisis estático con Ruff y Mypy; escaneo de dependencias.

## Tecnología

Python 3.12 · **FastAPI** · SQLAlchemy 2 + Alembic (SQLite / PostgreSQL) · pandas · scikit-learn · APScheduler · **React + TypeScript + Vite** · TanStack Query · Docker Compose · GitHub Actions.

## Cómo ejecutarlo

```bash
cp .env.example .env

# Backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]" -c requirements-lock.txt   # Linux/macOS: .venv/bin/pip
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Frontend (otra terminal)
cd frontend
npm ci
npm run dev        # http://localhost:5173
```

Pruebas: `make test`. Documentación completa (arquitectura, datos, modelos, seguridad, operación) en [`README_ES.md`](README_ES.md) y en [`docs/`](docs/).

> Análisis probabilístico informativo. No garantiza resultados y no es asesoría financiera.

---

# English

KalshiGuard pulls real public data from Kalshi and Binance (BTCUSDT) and conservatively answers whether a Bitcoin prediction market is worth trading. The output is always one of six states: **UP**, **DOWN**, **DO NOT TRADE**, **MISSING DATA**, **INCOMPATIBLE MARKET** or **VALIDATION IN PROGRESS**. Until a model has been validated, it honestly shows "VALIDATION IN PROGRESS" instead of faking an UP/DOWN.

**What it does NOT do:** it never places, modifies or cancels orders, never touches private accounts or balances, never handles money, and never promises outcomes.

## Highlights

- **Read-only enforced by tests:** an automated test (`test_read_only_guard.py`) fails if the code attempts anything other than a public read request.
- **Market interpreter:** turns each Kalshi market's free text into a normalized structure (direction, threshold, horizon).
- **Data quality and drift detection:** validates incoming data and flags when the model stops being reliable.
- **Calibrated models** (scikit-learn) with walk-forward validation and a champion/challenger registry; the final call is made by a deterministic, auditable decision engine.
- **Spanish-only UI**, checked by a script in CI (the product is intentionally in Spanish).
- **Tests:** 355 backend (93 % coverage) and 12 frontend; Ruff and Mypy static analysis; dependency scanning.

## Tech

Python 3.12 · **FastAPI** · SQLAlchemy 2 + Alembic (SQLite / PostgreSQL) · pandas · scikit-learn · APScheduler · **React + TypeScript + Vite** · TanStack Query · Docker Compose · GitHub Actions.

## Run it

Same commands as above. Full documentation (in Spanish) in [`README_ES.md`](README_ES.md) and [`docs/`](docs/).

> Informational probabilistic analysis. No guarantee of results; not financial advice.

MIT License