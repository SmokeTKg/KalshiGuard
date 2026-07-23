"""Pruebas de la sección 4.1: KalshiGuard es estrictamente de solo lectura.

Ahora que existen clientes reales de Kalshi y Binance (fase 3), estas pruebas
verifican: (1) que los wrappers HTTP y WebSocket no exponen verbos de
escritura, (2) que no hay verbos de escritura HTTP dirigidos a dominios de
Kalshi o Binance en todo el código fuente del backend, y (3) que
`KalshiClient` no define ningún método de libro de órdenes, ya que ese
endpoint exige autenticación (sección 9.1: "No uses endpoints privados";
ver `docs/FUENTES_DE_DATOS.md`).
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path

import pytest

from app.clients.kalshi_client import KalshiClient
from app.security.readonly_http_client import ReadOnlyHttpClient, ReadOnlyViolationError
from app.security.readonly_websocket_client import ReadOnlyWebSocketClient

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
# Fase 10: se amplió de `app/` a también `scripts/` — desde la fase 8,
# `scripts/train_model.py` llama de verdad a Kalshi/Binance (vía
# `DatasetBuilder`) para reconstruir ejemplos históricos, y la auditoría
# original no lo cubría.
BACKEND_SCAN_DIRS = (_BACKEND_ROOT / "app", _BACKEND_ROOT / "scripts")

FORBIDDEN_METHODS = ("post", "put", "patch", "delete")
EXTERNAL_DOMAINS = ("kalshi", "binance")


def _iter_python_files() -> list[Path]:
    return [path for directory in BACKEND_SCAN_DIRS for path in directory.rglob("*.py")]


@pytest.mark.parametrize("method", FORBIDDEN_METHODS)
def test_readonly_http_client_rejects_write_verbs(method: str) -> None:
    client = ReadOnlyHttpClient(base_url="https://example.test")
    with pytest.raises(ReadOnlyViolationError):
        getattr(client, method)


@pytest.mark.parametrize("method", ["send", "send_text", "send_bytes"])
def test_readonly_websocket_client_rejects_write_methods(method: str) -> None:
    client = ReadOnlyWebSocketClient("wss://example.test/ws")
    with pytest.raises(ReadOnlyViolationError):
        getattr(client, method)


def test_kalshi_client_has_no_orderbook_method() -> None:
    """El endpoint de libro de órdenes de Kalshi exige autenticación; KalshiGuard
    no lo usa deliberadamente. Esta prueba falla si alguien lo agrega sin
    revisar esa decisión (docs/DECISIONES_ARQUITECTONICAS.md)."""

    members = inspect.getmembers(KalshiClient, predicate=inspect.isfunction)
    method_names = {name for name, _ in members}
    assert not any("orderbook" in name.lower() for name in method_names)


def test_no_write_http_verbs_target_external_domains() -> None:
    """Búsqueda automática (sección 4.1): ningún archivo debe combinar un verbo de
    escritura HTTP con un dominio de Kalshi o Binance en la misma vecindad de código."""

    offenders: list[str] = []
    pattern = re.compile(r"\.(post|put|patch|delete)\s*\(", re.IGNORECASE)

    for path in _iter_python_files():
        text = path.read_text(encoding="utf-8")
        if any(domain in text.lower() for domain in EXTERNAL_DOMAINS):
            for match in pattern.finditer(text):
                offenders.append(f"{path}:{match.start()}")

    assert not offenders, f"Verbos de escritura encontrados cerca de dominios externos: {offenders}"


def test_no_websocket_send_calls_anywhere_in_backend() -> None:
    """Ningún archivo debe llamar a `.send(` sobre una conexión WebSocket."""

    offenders: list[str] = []
    pattern = re.compile(r"\bws\w*\.send\w*\s*\(", re.IGNORECASE)

    for path in _iter_python_files():
        text = path.read_text(encoding="utf-8")
        for match in pattern.finditer(text):
            offenders.append(f"{path}:{match.start()}")

    assert not offenders, f"Llamadas a .send( encontradas: {offenders}"
