"""Pruebas de la sección 4.1: KalshiGuard es estrictamente de solo lectura.

Estas pruebas se amplían en la fase 3 cuando existan clientes reales de Kalshi
y Binance. Por ahora verifican: (1) que el wrapper HTTP no expone verbos de
escritura, y (2) que no hay verbos de escritura HTTP dirigidos a dominios de
Kalshi o Binance en todo el código fuente del backend.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.security.readonly_http_client import ReadOnlyHttpClient, ReadOnlyViolationError

BACKEND_APP_DIR = Path(__file__).resolve().parent.parent / "app"

FORBIDDEN_METHODS = ("post", "put", "patch", "delete")
EXTERNAL_DOMAINS = ("kalshi", "binance")


@pytest.mark.parametrize("method", FORBIDDEN_METHODS)
def test_readonly_client_rejects_write_verbs(method: str) -> None:
    client = ReadOnlyHttpClient(base_url="https://example.test")
    with pytest.raises(ReadOnlyViolationError):
        getattr(client, method)


def test_no_write_http_verbs_target_external_domains() -> None:
    """Búsqueda automática (sección 4.1): ningún archivo debe combinar un verbo de
    escritura HTTP con un dominio de Kalshi o Binance en la misma vecindad de código."""

    offenders: list[str] = []
    pattern = re.compile(r"\.(post|put|patch|delete)\s*\(", re.IGNORECASE)

    for path in BACKEND_APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if any(domain in text.lower() for domain in EXTERNAL_DOMAINS):
            for match in pattern.finditer(text):
                offenders.append(f"{path}:{match.start()}")

    assert not offenders, f"Verbos de escritura encontrados cerca de dominios externos: {offenders}"
