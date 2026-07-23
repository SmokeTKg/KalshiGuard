from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import DriftSeverity
from app.repositories.drift_event_repository import DriftEventRepository

T0 = datetime(2026, 1, 1, tzinfo=UTC)


async def test_record_persists_a_drift_event(db_session: AsyncSession) -> None:
    repo = DriftEventRepository(db_session)
    event = await repo.record(
        detected_at=T0,
        signal="CALIBRATION",
        severity=DriftSeverity.SEVERE,
        message="La calibración se deterioró.",
        context={"ratio": 2.0},
    )
    assert event.id is not None
    assert event.severity == DriftSeverity.SEVERE


async def test_list_recent_orders_by_detected_at_descending(db_session: AsyncSession) -> None:
    repo = DriftEventRepository(db_session)
    await repo.record(
        detected_at=T0, signal="CALIBRATION", severity=DriftSeverity.MINOR, message="m1"
    )
    await repo.record(
        detected_at=T0 + timedelta(days=1),
        signal="ABSTENTION_RATE",
        severity=DriftSeverity.SEVERE,
        message="m2",
    )
    recent = await repo.list_recent()
    assert recent[0].signal == "ABSTENTION_RATE"
