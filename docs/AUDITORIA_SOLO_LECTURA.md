# Auditoría de solo lectura

Versión en español de [`READ_ONLY_AUDIT.md`](../READ_ONLY_AUDIT.md), generada al final de la fase 1. Se regenerará al final de cada fase que toque clientes de red, especialmente la fase 3 (clientes de Kalshi/Binance) y la fase 10 (auditoría final).

## Método

- Automático: `backend/tests/test_read_only_guard.py`, ejecutado con `make audit-read-only`.
  - Confirma que `app/security/readonly_http_client.py` lanza `ReadOnlyViolationError` ante `post`/`put`/`patch`/`delete`.
  - Busca en todos los archivos de `backend/app/**/*.py` verbos de escritura HTTP (`.post(`, `.put(`, `.patch(`, `.delete(`) junto a las cadenas `kalshi` o `binance`.
- Manual: lectura completa de todos los archivos bajo `backend/app/` al momento de esta auditoría.

## Archivos revisados

Todos los archivos bajo `backend/app/` en la fase 1: `main.py`, `config.py`, `logging_config.py`, `api/health.py`, `domain/enums.py`, `models/base.py`, `presentation/spanish_dictionary.py`, `security/readonly_http_client.py`.

## Dominios externos referenciados

Ninguno todavía. La fase 1 no contiene código de cliente de Kalshi ni de Binance: `KALSHI_BASE_URL`, `KALSHI_WS_URL`, `BINANCE_BASE_URL` y `BINANCE_WS_URL` existen solo como valores de configuración en `.env.example` / `app/config.py` y no se usan en ninguna solicitud todavía.

## Métodos HTTP presentes

- API interna (`app/api/health.py`): solo `GET`. El CORS en `app/main.py` está configurado con `allow_methods=["GET"]`.
- Clientes externos: ninguno implementado todavía.

## Rutas expuestas

- `GET /api/v1/health`
- `GET /api/v1/readiness`
- `GET /api/v1/system/status`

No existen rutas de escritura. No existen rutas relacionadas con trading.

## Resultado

**APROBADA** — no hay código de ejecución de órdenes, no hay verbos de escritura contra dominios externos, no hay acceso a cuentas privadas, no hay credenciales de trading en la configuración. Este resultado se reverificará después de que la fase 3 introduzca clientes reales de Kalshi/Binance.

## Excepciones justificadas

Ninguna por ahora.
