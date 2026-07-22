# Changelog

## Fase 1 — Base del monorepositorio

- Estructura de monorepositorio (`backend/`, `frontend/`, `docs/`, `data/`, `scripts/`, `.github/workflows/`).
- Backend FastAPI con `/api/v1/health`, `/api/v1/readiness`, `/api/v1/system/status`; configuración tipada validada al inicio; registro estructurado en JSON; SQLAlchemy 2 async + Alembic (sin tablas de dominio todavía).
- `ReadOnlyHttpClient`: cliente HTTP restringido a `GET` para proveedores externos, más pruebas automáticas de solo-lectura.
- Diccionario central de textos en español (`app/presentation/spanish_dictionary.py`) y enums internos en inglés (`app/domain/enums.py`) para los seis estados operativos.
- Frontend React + TypeScript + Vite + TanStack Query, con una página principal en español que consume `/system/status` y muestra el aviso de riesgo.
- Docker Compose (backend + frontend + PostgreSQL) y Dockerfiles — escritos por inspección, no verificados en este entorno por falta de Docker.
- CI de GitHub Actions: lint, tipado, pruebas backend y frontend, auditoría de solo lectura, migración en base temporal, build de frontend.
- `docs/PLAN_DE_IMPLEMENTACION.md`, `docs/CONTEXTO_BOT_ANTERIOR.md`, `README.md`, `README_ES.md`, `READ_ONLY_AUDIT.md`, `docs/AUDITORIA_SOLO_LECTURA.md`.
- 11 pruebas de backend y 2 de frontend, todas en verde; ruff, mypy y tsc sin errores.
