from apscheduler.schedulers.background import BackgroundScheduler
from .automation import adjust_priorities

scheduler = BackgroundScheduler()


def start_scheduler():
    scheduler.add_job(adjust_priorities, "interval", minutes=1)
    scheduler.start()
    print("🤖 AI Scheduler STARTED")
