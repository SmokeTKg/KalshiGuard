# Despliegue

Cómo poner en marcha KalshiGuard. Para configuración detallada de cada
variable, ver [`.env.example`](../.env.example) y `backend/app/config.py`
(cada variable se valida al iniciar; un valor inválido detiene el arranque
con un mensaje claro). Para la operación diaria una vez desplegado, ver
[`docs/OPERACION.md`](OPERACION.md).

## Opción 1: Docker Compose (recomendado)

```bash
cp .env.example .env
docker compose up --build
```

Levanta tres servicios (`docker-compose.yml`):

- `db`: PostgreSQL 16, con `HEALTHCHECK` propio; el backend espera a que esté
  listo (`depends_on: condition: service_healthy`).
- `backend`: construido desde `backend/Dockerfile` (usuario sin privilegios,
  dependencias fijadas por `requirements-lock.txt` — ver
  [`docs/SEGURIDAD.md`](SEGURIDAD.md)), expuesto en el puerto 8000. El volumen
  `./data:/app/data` persiste los artefactos de modelo entrenados
  (`MODEL_DIRECTORY`) fuera del contenedor.
- `frontend`: construido desde `frontend/Dockerfile` (etapa de compilación +
  `nginx:1.27-alpine` sirviendo los archivos estáticos), expuesto en el
  puerto 5173.

Con `docker-compose.yml`, `DATABASE_URL` se sobrescribe a
`postgresql+asyncpg://kalshiguard:kalshiguard@db:5432/kalshiguard` — las
credenciales de ejemplo son solo para uso local de un único usuario en su
propia máquina, nunca pensadas para un entorno multiusuario o expuesto a
Internet (ver el aviso más abajo).

**No verificado en este entorno de desarrollo**: Docker no estaba disponible
durante la construcción de este proyecto. Los `Dockerfile` y
`docker-compose.yml` se revisaron por inspección estática (sección de
seguridad: usuario sin privilegios, `.dockerignore`, dependencias fijadas)
pero no se ejecutaron. Verificar con un `docker compose up --build` real es
el primer paso recomendado antes de un despliegue en un entorno nuevo.

## Opción 2: sin Docker

```bash
cp .env.example .env

# Backend
cd backend
python -m venv .venv
./.venv/Scripts/pip install -e ".[dev]" -c requirements-lock.txt   # Linux/macOS: .venv/bin/pip
./.venv/Scripts/python -m alembic upgrade head
./.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Frontend (en otra terminal)
cd frontend
npm ci
npm run dev
```

Con SQLite (valor por defecto de `DATABASE_URL`), `alembic upgrade head` crea
`./data/kalshiguard.db` si no existe.

## Migraciones

Cada fase que cambió el esquema añadió una revisión de Alembic
(`backend/migrations/versions/`). `alembic upgrade head` aplica todas las
pendientes en orden; es seguro ejecutarlo repetidamente (Alembic registra la
revisión actual en la propia base de datos).

## Variables de entorno mínimas para producción

- `CORS_ALLOWED_ORIGINS`: debe incluir exactamente el origen real del
  frontend desplegado (nunca `*`, ver `docs/SEGURIDAD.md`).
- `DATABASE_URL`: PostgreSQL recomendado para cualquier uso más allá de
  pruebas locales (SQLite no soporta bien el acceso concurrente que exigen
  las tareas periódicas más el servidor web al mismo tiempo).
- `ENABLE_BACKGROUND_JOBS=true`: para que la ingesta, la decisión y la
  resolución de resultados corran automáticamente (ver `docs/OPERACION.md`).
- `MODEL_DIRECTORY`: debe apuntar a un volumen persistente si se usa Docker
  (ya configurado en `docker-compose.yml`) — de lo contrario, un modelo
  campeón promovido se perdería al recrear el contenedor.

## Aviso importante: no exponer directamente a Internet

KalshiGuard está diseñado como una herramienta de autoalojamiento para un
único usuario (sin autenticación, sin cuentas — ver
[`docs/PRIVACIDAD.md`](PRIVACIDAD.md)). `/docs` y `/redoc` (documentación
automática de FastAPI) quedan expuestos por defecto. Si se despliega en un
servidor accesible desde Internet, colóquese detrás de un proxy con control
de acceso (autenticación básica, VPN, o una red privada) — KalshiGuard mismo
no implementa autenticación de usuario porque no la necesita en el uso
previsto (un usuario, en su propia red).

## Respaldo y recuperación

Ver [`docs/RECUPERACION.md`](RECUPERACION.md) para la política de retención
(`DATA_RETENTION_DAYS`) y el procedimiento de respaldo/restauración de la
base de datos y de los artefactos de modelo.
