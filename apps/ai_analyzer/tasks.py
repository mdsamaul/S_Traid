"""
tasks.py - APScheduler-based auto prediction
Runs every N seconds, captures latest data and predicts future candles
"""
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
_scheduler = None


def prediction_job():
    """Periodic job: predict for BTC and ETH"""
    logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] Auto prediction cycle")
    
    try:
        from apps.ai_analyzer.ai_analyzer import run_analysis
        for coin in ['BTC', 'ETH']:
            try:
                result = run_analysis(coin)
                logger.info(
                    f"{coin}: {result['up_probability']}% UP | "
                    f"Future: {' → '.join(c['direction'] for c in result['future_candles'])}"
                )
            except Exception as e:
                logger.error(f"{coin} prediction error: {e}")
    except Exception as e:
        logger.error(f"Prediction job error: {e}")


def start_scheduler(interval: int = 30):
    global _scheduler
    if _scheduler and _scheduler.running:
        return _scheduler
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(
            prediction_job, 'interval', seconds=interval,
            id='auto_predict', replace_existing=True
        )
        _scheduler.start()
        logger.info(f"Scheduler started (every {interval}s)")
        prediction_job()  # Run immediately
        return _scheduler
    except ImportError:
        logger.error("pip install apscheduler")
    except Exception as e:
        logger.error(f"Scheduler error: {e}")
    return None


def stop_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def get_status():
    global _scheduler
    if _scheduler and _scheduler.running:
        jobs = _scheduler.get_jobs()
        return {'running': True, 'jobs': [{'id': j.id, 'next': str(j.next_run_time)} for j in jobs]}
    return {'running': False, 'jobs': []}
