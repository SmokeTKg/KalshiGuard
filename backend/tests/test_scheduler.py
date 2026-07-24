from __future__ import annotations

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.config import Settings
from app.models.base import get_session_factory
from app.workers.scheduler import build_scheduler


def test_build_scheduler_registers_expected_jobs_with_configured_intervals() -> None:
    settings = Settings(
        _env_file=None,
        market_refresh_seconds=45,
        binance_tick_seconds=3,
        binance_orderbook_refresh_seconds=7,
        binance_candles_refresh_seconds=20,
        decision_refresh_seconds=15,
        outcome_resolution_seconds=100,
    )
    scheduler = build_scheduler(settings, get_session_factory())

    jobs = {job.id: job for job in scheduler.get_jobs()}
    assert set(jobs) == {
        "market_discovery",
        "kalshi_snapshots",
        "binance_tick",
        "binance_orderbook_refresh",
        "binance_candles",
        "decision_cycle",
        "outcome_resolution",
    }
    assert jobs["market_discovery"].trigger.interval.total_seconds() == 45
    assert jobs["kalshi_snapshots"].trigger.interval.total_seconds() == 45
    assert jobs["binance_tick"].trigger.interval.total_seconds() == 3
    assert jobs["binance_orderbook_refresh"].trigger.interval.total_seconds() == 7
    assert jobs["binance_candles"].trigger.interval.total_seconds() == 20
    assert jobs["outcome_resolution"].trigger.interval.total_seconds() == 100
    for job in jobs.values():
        assert job.max_instances == 1

    # Las tareas de ingesta siguen siendo de intervalo; solo la decisión es cron.
    assert isinstance(jobs["binance_tick"].trigger, IntervalTrigger)
    assert isinstance(jobs["decision_cycle"].trigger, CronTrigger)

    # Regresión: el valor por defecto de APScheduler (1s) hacía que
    # market_discovery/kalshi_snapshots se perdieran (misfire) en todos los
    # ciclos observados en vivo contra producción (ver docstring de scheduler.py).
    assert jobs["market_discovery"].misfire_grace_time == 22
    assert jobs["kalshi_snapshots"].misfire_grace_time == 22
    assert jobs["binance_tick"].misfire_grace_time == 10  # mínimo, la mitad de 3 sería 1
    # mínimo, la mitad de 7 sería 3
    assert jobs["binance_orderbook_refresh"].misfire_grace_time == 10
    assert jobs["binance_candles"].misfire_grace_time == 10
    assert jobs["outcome_resolution"].misfire_grace_time == 50


def test_decision_cycle_runs_at_the_configured_minutes() -> None:
    settings = Settings(_env_file=None, decision_schedule_minutes="14,29,44,59")
    scheduler = build_scheduler(settings, get_session_factory())

    decision_job = next(job for job in scheduler.get_jobs() if job.id == "decision_cycle")
    trigger = decision_job.trigger
    assert isinstance(trigger, CronTrigger)

    # El campo "minute" del cron debe expresar exactamente 14,29,44,59.
    minute_field = next(field for field in trigger.fields if field.name == "minute")
    assert str(minute_field) == "14,29,44,59"
    # coalesce + max_instances evitan evaluaciones duplicadas si el proceso
    # sigue vivo entre disparos.
    assert decision_job.max_instances == 1
    assert decision_job.coalesce is True
