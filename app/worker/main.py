from arq import cron
from arq.connections import RedisSettings

from app.config import get_settings
from app.logging import setup_logging
from app.worker.tasks import send_due_reminders

setup_logging()
settings = get_settings()


class WorkerSettings:
    functions = [send_due_reminders]
    cron_jobs = [cron(send_due_reminders, minute=set(range(60)))]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 10
    job_timeout = 60
