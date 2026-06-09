import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timezone

from .database import SessionLocal
from .services import fetch_all_feeds
from .config import settings

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone="UTC")


def scheduled_fetch():
    logger.info(f"Starting scheduled feed fetch at {datetime.now(timezone.utc)}")
    db = SessionLocal()
    try:
        result = fetch_all_feeds(db)
        logger.info(f"Scheduled fetch complete: {result['new']} new, {result['updated']} updated")
    except Exception as e:
        logger.error(f"Scheduled fetch failed: {e}")
    finally:
        db.close()


def start_scheduler():
    if not scheduler.get_job("feed_fetch"):
        scheduler.add_job(
            scheduled_fetch,
            IntervalTrigger(minutes=settings.FEED_REFRESH_INTERVAL),
            id="feed_fetch",
            replace_existing=True,
            next_run_time=datetime.now(timezone.utc),
        )
        scheduler.start()
        logger.info(f"Scheduler started with {settings.FEED_REFRESH_INTERVAL} minute interval")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")


def trigger_manual_fetch():
    job = scheduler.get_job("feed_fetch")
    if job:
        job.modify(next_run_time=datetime.now(timezone.utc))
        logger.info("Manual feed fetch triggered")
