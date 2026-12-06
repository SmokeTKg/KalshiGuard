# Read-Only Audit

Final regeneration at the end of Phase 10 (final audit). Previously
regenerated at the end of Phase 4 (persistence and ingestion), Phase 3
(Kalshi/Binance clients), and Phase 1 (empty state, no clients yet).

## What changed since the Phase 4 audit

- **Phase 7** (`OutcomeResolver`, `app/services/outcome_resolver.py`): calls
  only `KalshiClient.get_market` (`GET /markets/{ticker}`) to fetch the
  official result of a closed market — never Binance (especificación section
  31: outcome resolution must use Kalshi's own declared result, not an
  independent price check).
- **Phase 8** (`app/ml/`, `backend/scripts/train_model.py`): introduces the
  first backend code *outside* `app/` that talks to real external APIs —
  `DatasetBuilder` calls `KalshiClient.list_markets`/`get_candlesticks` and
  `BinanceClient.get_klines` to reconstruct historical training examples.
  Both clients are still built exclusively on `ReadOnlyHttpClient` (no new
  HTTP wrapper was introduced), so no new write-capable path exists — but
  this audit's automated scan previously only covered `backend/app/`, not
  `backend/scripts/`. **This was a real gap, fixed in this phase**: `
  backend/tests/test_read_only_guard.py` now scans both `app/` and
  `scripts/` (`BACKEND_SCAN_DIRS`).
- **Phase 8** also adds `champion_model.py` (`joblib.load` on a local model
  artifact — no network I/O) and `scripts/rollback_model.py` (database only,
  no network I/O).
- **Phases 9-10**: `DriftDetectionService` and the new security middleware
  (`app/security/http_middleware.py`) operate entirely on already-persisted
  data or on the API's own incoming requests — no new external HTTP calls.

## Method

- Automated: `backend/tests/test_read_only_guard.py`, run via
  `make audit-read-only`.
  - `ReadOnlyHttpClient` and `ReadOnlyWebSocketClient` raise
    `ReadOnlyViolationError` for write verbs/methods
    (`post`/`put`/`patch`/`delete`/`request`/`stream`/`send`/`send_text`/`send_bytes`).
  - Greps every `.py` file under `backend/app/` **and `backend/scripts/`**
    (widened in Phase 10) for HTTP write verbs (`.post(`, `.put(`, `.patch(`,
    `.delete(`) near a Kalshi/Binance domain reference, and for `ws*.send(`
    calls anywhere in either tree.
  - Asserts `KalshiClient` defines no method with "orderbook" in its name
    (that endpoint requires authentication — see below).
- Manual: full read of every file under `backend/app/clients/`,
  `backend/app/security/`, `backend/app/ml/`, and `backend/scripts/` at the
  time of this audit.

## Files reviewed

All files under `backend/app/` and `backend/scripts/` as of Phase 10, with
particular attention to `app/clients/kalshi_client.py`,
`app/clients/kalshi_mapper.py`, `app/clients/binance_client.py`,
`app/clients/binance_orderbook.py`, `app/security/readonly_http_client.py`,
`app/security/readonly_websocket_client.py`, `app/services/outcome_resolver.py`,
`app/ml/dataset.py`, `app/ml/champion_model.py`, `scripts/train_model.py`,
and `scripts/rollback_model.py`.

## External domains referenced

- `external-api.kalshi.com` (REST, public endpoints only: `/markets`,
  `/markets/{ticker}`, `/events`, `/series/{s}/markets/{t}/candlesticks`).
- `api.binance.com` (REST: `/api/v3/ticker/bookTicker`, `/api/v3/depth`,
  `/api/v3/klines`).
- `stream.binance.com:9443` (WebSocket, subscribe-and-receive only, raw
  single-stream URL — never sends a subscription message).

Kalshi's authenticated endpoints (`GET /markets/{ticker}/orderbook`, and all
WebSocket channels) are never called anywhere in the codebase, including the
Phase 8 training pipeline. Verified both by the automated grep/method-existence
tests and by manual review.

## HTTP/WS methods present

- Internal API (`app/api/health.py`, `markets.py`, `decisions.py`): `GET`
  only, enforced by `CORSMiddleware(allow_methods=["GET"])` in `app/main.py`.
- Kalshi client: `GET` only, all methods confirmed public
  (`security: []` in Kalshi's own OpenAPI spec, verified 2026-07-22).
- Binance client: `GET` only.
- Binance WebSocket: receive-only (`ReadOnlyWebSocketClient` never sends a
  message; the raw stream URL starts emitting on connect).
- `scripts/train_model.py` / `app/ml/dataset.py`: `GET` only, via the same
  `KalshiClient`/`BinanceClient` used by the live system — no separate,
  unaudited HTTP path.

## Exposed routes

`GET /api/v1/health`, `/readiness`, `/system/status`, `/markets`,
`/markets/{market_id}`, `/markets/{market_id}/presentation`,
`/decisions/latest`, `/decisions/history`, `/decisions/metrics`. No write
routes exist. No trading-related routes exist. See
`docs/SEGURIDAD.md` for the full section-41 security review of this surface
(CORS, security headers, request size limits, etc.).

## Result

**PASS** — no order-execution code, no write verbs against external domains
(now verified across both `app/` and `scripts/`), no WebSocket send calls, no
private-account access, no trading credentials in configuration, no use of
Kalshi's authenticated order-book or WebSocket endpoints. This is the final
regeneration for this project (Phase 10); any future phase that adds new
backend source directories should extend `BACKEND_SCAN_DIRS` in
`test_read_only_guard.py` accordingly.

## Justified exceptions

None. The deliberate omission of Kalshi's order-book endpoint is documented
in `docs/DECISIONES_ARQUITECTONICAS.md` (D7) and `docs/FUENTES_DE_DATOS.md`.
