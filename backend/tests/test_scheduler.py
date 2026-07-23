from __future__ import annotations

from app.config import Settings
from app.models.base import get_session_factory
from app.workers.scheduler import build_scheduler


def test_build_scheduler_registers_expected_jobs_with_configured_intervals() -> None:
    settings = Settings(
        _env_file=None,
        market_refresh_seconds=45,
        binance_tick_seconds=3,
        binance_orderbook_refresh_seconds=7,
    )
    scheduler = build_scheduler(settings, get_session_factory())

    jobs = {job.id: job for job in scheduler.get_jobs()}
    assert set(jobs) == {
        "market_discovery",
        "kalshi_snapshots",
        "binance_tick",
        "binance_orderbook_refresh",
    }
    assert jobs["market_discovery"].trigger.interval.total_seconds() == 45
    assert jobs["kalshi_snapshots"].trigger.interval.total_seconds() == 45
    assert jobs["binance_tick"].trigger.interval.total_seconds() == 3
    assert jobs["binance_orderbook_refresh"].trigger.interval.total_seconds() == 7
    for job in jobs.values():
        assert job.max_instances == 1
