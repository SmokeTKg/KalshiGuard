"""Prueba el comportamiento de auditoría de `IngestionJobs._run_job` (sección 43:
"Registrar inicio y final", "Manejar fallos parciales", "No bloquear la API")
sin llamar a proveedores externos reales."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.audit_event import AuditEvent
from app.workers.ingestion_jobs import IngestionJobs


def _jobs(session_factory: async_sessionmaker[AsyncSession]) -> IngestionJobs:
    return IngestionJobs(
        session_factory=session_factory,
        kalshi_base_url="https://external-api.kalshi.com/trade-api/v2",
        binance_base_url="https://api.binance.com",
    )


async def test_run_job_records_success_audit_event(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    jobs = _jobs(db_session_factory)

    async def fake_body(session: AsyncSession) -> dict:
        return {"ok": True}

    await jobs._run_job("fake_success", fake_body)

    async with db_session_factory() as session:
        events = (await session.execute(select(AuditEvent))).scalars().all()
    assert len(events) == 1
    assert events[0].component == "ingestion.fake_success"
    assert events[0].result == "ok"
    assert events[0].context == {"ok": True}


async def test_run_job_records_failure_audit_event_and_does_not_raise(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    jobs = _jobs(db_session_factory)

    async def failing_body(session: AsyncSession) -> dict:
        raise RuntimeError("proveedor externo no disponible")

    await jobs._run_job("fake_failure", failing_body)  # no debe propagar la excepción

    async with db_session_factory() as session:
        events = (await session.execute(select(AuditEvent))).scalars().all()
    assert len(events) == 1
    assert events[0].result == "error"
    assert "proveedor externo no disponible" in events[0].context["error"]
