from __future__ import annotations

import pytest

from app.security.readonly_http_client import ReadOnlyViolationError
from app.security.readonly_websocket_client import ReadOnlyWebSocketClient


class _FakeConnection:
    def __init__(self, messages: list[str]) -> None:
        self._messages = iter(messages)
        self.closed = False

    async def recv(self) -> str:
        try:
            return next(self._messages)
        except StopIteration as exc:
            raise RuntimeError("no hay más mensajes falsos") from exc

    async def close(self) -> None:
        self.closed = True


@pytest.mark.parametrize("method", ["send", "send_text", "send_bytes"])
async def test_rejects_write_methods(method: str) -> None:
    async def connector(_url: str) -> _FakeConnection:
        return _FakeConnection([])

    async with ReadOnlyWebSocketClient("wss://example.test/ws", connector=connector) as client:
        with pytest.raises(ReadOnlyViolationError):
            getattr(client, method)


async def test_receives_messages_in_order() -> None:
    fake = _FakeConnection(["primero", "segundo"])

    async def connector(_url: str) -> _FakeConnection:
        return fake

    received = []
    async with ReadOnlyWebSocketClient("wss://example.test/ws", connector=connector) as client:
        received.append(await client.__anext__())
        received.append(await client.__anext__())

    assert received == ["primero", "segundo"]
    assert fake.closed is True


async def test_iterating_without_context_manager_raises() -> None:
    client = ReadOnlyWebSocketClient("wss://example.test/ws")
    with pytest.raises(RuntimeError):
        await client.__anext__()
