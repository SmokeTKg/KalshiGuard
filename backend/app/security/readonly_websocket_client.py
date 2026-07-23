"""Capa WebSocket restringida a suscripción y recepción (sección 4.1).

Al igual que `ReadOnlyHttpClient`, esta clase no define un método `send`, así
que ningún código puede enviar un mensaje de escritura por accidente. Para
proveedores como Binance, cuya URL de "raw stream" (`/ws/<symbol>@<stream>`)
ya empieza a emitir datos en cuanto se conecta, esto es suficiente: nunca hace
falta enviar un mensaje de suscripción.

El parámetro `connector` permite inyectar una conexión falsa en pruebas sin
abrir un socket real; por defecto usa `websockets.connect`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from types import TracebackType
from typing import Any, Protocol

import websockets

from app.security.readonly_http_client import ReadOnlyViolationError


class _Receivable(Protocol):
    async def recv(self) -> Any: ...

    async def close(self) -> None: ...


Connector = Callable[[str], Awaitable[_Receivable]]


async def _default_connector(url: str) -> _Receivable:
    return await websockets.connect(url)


class ReadOnlyWebSocketClient:
    def __init__(self, url: str, connector: Connector | None = None) -> None:
        self._url = url
        self._connector = connector or _default_connector
        self._connection: _Receivable | None = None

    async def __aenter__(self) -> ReadOnlyWebSocketClient:
        self._connection = await self._connector(self._url)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._connection is not None:
            await self._connection.close()
            self._connection = None

    def __aiter__(self) -> ReadOnlyWebSocketClient:
        return self

    async def __anext__(self) -> Any:
        if self._connection is None:
            raise RuntimeError("La conexión no está abierta; usa 'async with'.")
        return await self._connection.recv()

    def __getattr__(self, name: str) -> Any:
        if name in {"send", "send_text", "send_bytes"}:
            raise ReadOnlyViolationError(
                f"KalshiGuard es de solo lectura: el método '{name}' no está permitido "
                "sobre una conexión WebSocket a un proveedor externo."
            )
        raise AttributeError(name)
