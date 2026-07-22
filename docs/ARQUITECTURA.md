# Arquitectura (estado al final de la fase 1)

Este documento describe únicamente lo que existe en el código hoy. Se ampliará al final de cada fase; no anticipa componentes que todavía no se han escrito.

## Vista general

```text
frontend (React + TS + Vite)  --GET-->  backend (FastAPI)  --GET-->  [Kalshi, Binance]  (fase 3, todavía no implementado)
                                              |
                                              v
                                    SQLAlchemy 2 async + Alembic
                                    (SQLite local / PostgreSQL vía Docker)
```

## Backend (`backend/app/`)

- `main.py`: aplicación FastAPI, CORS restringido a `GET`, middleware de `correlation_id`, manejador global de excepciones que nunca expone trazas al cliente.
- `config.py`: configuración tipada (`pydantic-settings`), validada al iniciar el proceso (falla rápido con mensaje claro si un valor es inválido).
- `logging_config.py`: registro estructurado en JSON vía `structlog`.
- `api/health.py`: `/health`, `/readiness` (comprueba conectividad real con la base de datos), `/system/status` (estado comprensible, sin secretos).
- `domain/enums.py`: el conjunto cerrado de estados operativos y demás enumeraciones internas, siempre en inglés a nivel de código.
- `presentation/spanish_dictionary.py`: única fuente de verdad para textos visibles en español; ningún otro módulo debe construir strings de usuario fuera de aquí.
- `models/base.py`: base declarativa de SQLAlchemy 2 y fábrica de sesiones async. Sin tablas de dominio todavía — llegan en la fase 4 junto con los repositorios que las usan.
- `security/readonly_http_client.py`: único punto permitido para hablar por HTTP con proveedores externos; no expone métodos de escritura.
- `migrations/`: Alembic configurado y verificado (genera y aplica una migración vacía correctamente); el primer esquema real se agrega en la fase 4.

## Frontend (`frontend/src/`)

- `app/App.tsx`: raíz de la aplicación, provee `QueryClientProvider`.
- `pages/PaginaPrincipal.tsx`: única página hasta ahora; consume `/system/status` vía `useEstadoSistema` y muestra el aviso de riesgo.
- `content/textos.ts`: diccionario central de textos en español, equivalente en el frontend al `spanish_dictionary.py` del backend.
- `services/apiClient.ts`: cliente HTTP mínimo (`fetch`, solo `GET`) hacia la API interna.
- `types/estadoSistema.ts`: tipo compartido con la forma exacta de `/system/status`.

## Dominio (`backend/app/domain/`, fase 2)

- `entities.py`: `RawMarketInput` (metadatos crudos de un mercado, independientes del proveedor) y `NormalizedMarket` (representación semántica normalizada, sección 7).
- `market_direction_interpreter.py`: `MarketDirectionInterpreter`, que convierte lo primero en lo segundo. Prioriza umbrales estructurados sobre heurísticas de texto; nunca decide una dirección a partir de palabras sueltas. Ver `docs/INTERPRETACION_DE_MERCADOS.md`.
- `direction_translation.py`: traduce una dirección esperada de Bitcoin (SUBE/BAJA) al lado favorecido de un mercado (SÍ/NO/ninguno), como función pura basada en el tipo de evento y el comparador.
- 24 pruebas cubriendo múltiples formulaciones de mercado (umbral simple, rango, toque de nivel, cambio porcentual, métricas no direccionales, activos no-Bitcoin, señales contradictorias, datos estructurados).

## Lo que deliberadamente no existe todavía

- Clientes de Kalshi/Binance (fase 3).
- Cualquier tabla de dominio (`markets`, `market_snapshots`, `decision_records`, etc. — fase 4 y siguientes).
- Cualquier variable, modelo, calibración o motor de decisión (fases 5 a 9).

## Verificado vs. no verificado

| Componente | Estado |
|---|---|
| Backend arranca y responde | Verificado localmente (`uvicorn`, curl) |
| Frontend arranca y consume el backend | Verificado localmente (build + servidor de desarrollo + inspección de red del navegador) |
| Alembic genera y aplica migraciones | Verificado localmente (SQLite) |
| Docker / docker-compose | No verificado — Docker no está disponible en este entorno de desarrollo |
| Conexión real a Kalshi o Binance | No aplica todavía (fase 3) |
