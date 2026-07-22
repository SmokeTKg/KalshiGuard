from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_health_returns_ok() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["estado"] == "ok"
    assert "marca_temporal" in body


@pytest.mark.asyncio
async def test_readiness_reports_database() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/readiness")
    assert response.status_code == 200
    assert "base_de_datos" in response.json()


@pytest.mark.asyncio
async def test_system_status_has_no_english_leakage() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/system/status")
    body = response.json()
    assert body["modelo"] == "VALIDACIÓN EN CURSO"
