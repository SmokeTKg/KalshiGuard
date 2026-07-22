# Read-Only Audit

Generated at the end of Phase 1 (monorepo base). Regenerated at the end of every phase that touches network clients, most notably Phase 3 (Kalshi/Binance clients) and Phase 10 (final audit).

## Method

- Automated: `backend/tests/test_read_only_guard.py`, run via `make audit-read-only`.
  - Confirms `app/security/readonly_http_client.py` raises `ReadOnlyViolationError` for `post`/`put`/`patch`/`delete`.
  - Greps every `backend/app/**/*.py` file for HTTP write verbs (`.post(`, `.put(`, `.patch(`, `.delete(`) co-occurring with the strings `kalshi` or `binance`.
- Manual: full read of every file under `backend/app/` at the time of this audit.

## Files reviewed

All files under `backend/app/` as of Phase 1: `main.py`, `config.py`, `logging_config.py`, `api/health.py`, `domain/enums.py`, `models/base.py`, `presentation/spanish_dictionary.py`, `security/readonly_http_client.py`.

## External domains referenced

None yet. Phase 1 does not contain any Kalshi or Binance client code — `KALSHI_BASE_URL`, `KALSHI_WS_URL`, `BINANCE_BASE_URL`, `BINANCE_WS_URL` exist only as configuration values in `.env.example` / `app/config.py` and are not dereferenced anywhere yet.

## HTTP methods present

- Internal API (`app/api/health.py`): `GET` only. CORS in `app/main.py` is configured with `allow_methods=["GET"]`.
- External clients: none implemented yet.

## Exposed routes

- `GET /api/v1/health`
- `GET /api/v1/readiness`
- `GET /api/v1/system/status`

No write routes exist. No trading-related routes exist.

## Result

**PASS** — no order-execution code, no write verbs against external domains, no private-account access, no trading credentials in configuration. This result will be re-verified after Phase 3 introduces real Kalshi/Binance clients.

## Justified exceptions

None so far.
