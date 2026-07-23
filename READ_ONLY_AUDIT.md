# Read-Only Audit

Regenerated at the end of Phase 4 (persistence and ingestion). Previously generated at the end of Phase 3 (Kalshi/Binance clients) and Phase 1 (empty state, no clients yet).

## Phase 4 addition: a live, continuously-running scheduler

Phase 4 adds `IngestionJobs`/`build_scheduler`, which run four periodic jobs indefinitely inside the FastAPI process. This was manually run live against production for several minutes (see `docs/PLAN_DE_IMPLEMENTACION.md`, Phase 4 log): every external call observed in the logs was `GET` (confirmed via `httpx` request logging), and every write happened only against the local SQLite database, never against Kalshi or Binance. The automated write-verb grep in this audit covers `app/ingestion/` and `app/workers/` the same as every other module.

## Method

- Automated: `backend/tests/test_read_only_guard.py`, run via `make audit-read-only`.
  - `ReadOnlyHttpClient` and `ReadOnlyWebSocketClient` raise `ReadOnlyViolationError` for write verbs/methods (`post`/`put`/`patch`/`delete`/`request`/`stream`/`send`/`send_text`/`send_bytes`).
  - Greps every `backend/app/**/*.py` file for HTTP write verbs (`.post(`, `.put(`, `.patch(`, `.delete(`) and for `ws*.send(` calls anywhere in the backend.
  - Asserts `KalshiClient` defines no method with "orderbook" in its name (that endpoint requires authentication — see below).
- Manual: full read of every file under `backend/app/clients/` and `backend/app/security/` at the time of this audit.

## Files reviewed

All files under `backend/app/` as of Phase 3, in particular the new `app/clients/kalshi_client.py`, `app/clients/kalshi_mapper.py`, `app/clients/binance_client.py`, `app/clients/binance_orderbook.py`, and `app/security/readonly_websocket_client.py`.

## External domains referenced

- `external-api.kalshi.com` (REST, public endpoints only: `/markets`, `/markets/{ticker}`, `/events`, `/series/{s}/markets/{t}/candlesticks`).
- `api.binance.com` (REST: `/api/v3/ticker/bookTicker`, `/api/v3/depth`, `/api/v3/klines`).
- `stream.binance.com:9443` (WebSocket, subscribe-and-receive only, raw single-stream URL — never sends a subscription message).

Kalshi's authenticated endpoints (`GET /markets/{ticker}/orderbook`, and all WebSocket channels) are never called anywhere in the codebase. Verified both by the automated grep/method-existence tests and by manual review.

## HTTP/WS methods present

- Internal API (`app/api/health.py`): `GET` only.
- Kalshi client: `GET` only, all four methods confirmed public (`security: []` in Kalshi's own OpenAPI spec, verified 2026-07-22).
- Binance client: `GET` only.
- Binance WebSocket: receive-only (`ReadOnlyWebSocketClient` never sends a message; the raw stream URL starts emitting on connect).

## Exposed routes

Unchanged from Phase 1: `GET /api/v1/health`, `GET /api/v1/readiness`, `GET /api/v1/system/status`. No write routes exist. No trading-related routes exist.

## Result

**PASS** — no order-execution code, no write verbs against external domains, no WebSocket send calls, no private-account access, no trading credentials in configuration, no use of Kalshi's authenticated order-book or WebSocket endpoints. This result will be re-verified after Phase 4 wires these clients into a running ingestion process, and again at the Phase 10 final audit.

## Justified exceptions

None so far. The deliberate omission of Kalshi's order-book endpoint is documented in `docs/DECISIONES_ARQUITECTONICAS.md` (D7) and `docs/FUENTES_DE_DATOS.md`.
