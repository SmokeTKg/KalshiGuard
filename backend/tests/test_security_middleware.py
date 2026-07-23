"""Pruebas de los middlewares de seguridad HTTP (sección 41: "Encabezados de
seguridad" y "Límite de tamaño de solicitudes")."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_health_response_includes_security_headers() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == "default-src 'none'"


@pytest.mark.asyncio
async def test_oversized_request_body_is_rejected() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(
            "/api/v1/health",
            headers={"content-length": str(32 * 1024)},
        )

    assert response.status_code == 413


@pytest.mark.asyncio
async def test_normal_sized_request_is_accepted() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/health", headers={"content-length": "0"})

    assert response.status_code == 200
