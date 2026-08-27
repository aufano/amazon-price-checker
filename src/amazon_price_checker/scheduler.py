from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from amazon_price_checker.checker import run_checks
from amazon_price_checker.config import get_settings

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    settings = get_settings()
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_checks,
        trigger="interval",
        seconds=settings.check_interval_seconds,
        id="price_check",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    _scheduler = scheduler
    logger.info(
        "Scheduler iniciado: cada %s s",
        settings.check_interval_seconds,
    )
    return scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
