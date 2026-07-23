"""Cliente HTTP restringido a GET para proveedores externos (sección 4.1).

Este es el único punto permitido para hablar con Kalshi o Binance por HTTP.
Cualquier intento de usar POST/PUT/PATCH/DELETE lanza `ReadOnlyViolationError`
antes de que la solicitud salga del proceso. `app/clients/*` (fase 3) debe
construirse exclusivamente sobre esta clase.
"""

from __future__ import annotations

from types import TracebackType
from typing import Any

import httpx


class ReadOnlyViolationError(RuntimeError):
    """Se lanza si algún código intenta una operación de escritura contra un proveedor externo."""


class ReadOnlyHttpClient:
    """Envoltorio de `httpx.AsyncClient` que solo expone `get`.

    Deliberadamente no implementa `post`, `put`, `patch`, `delete` ni `request`
    con verbos arbitrarios: no existen como métodos, así que no pueden invocarse
    por accidente ni por un error de copiar/pegar.
    """

    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        headers: dict[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """`transport` permite inyectar un `httpx.MockTransport` en pruebas
        (ver `backend/tests/fixtures/`) sin abrir conexiones de red reales."""

        self._client = httpx.AsyncClient(
            base_url=base_url, timeout=timeout, headers=headers or {}, transport=transport
        )

    async def get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        response = await self._client.get(path, params=params)
        response.raise_for_status()
        return response

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> ReadOnlyHttpClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    def __getattr__(self, name: str) -> Any:
        forbidden = {"post", "put", "patch", "delete", "request", "stream"}
        if name in forbidden:
            raise ReadOnlyViolationError(
                f"KalshiGuard es de solo lectura: el método '{name}' no está permitido "
                "contra proveedores externos."
            )
        raise AttributeError(name)
