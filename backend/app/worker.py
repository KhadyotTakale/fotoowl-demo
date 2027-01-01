"""The program that does the long work. Start one for each queue:

celery -A app.worker worker --pool solo --queues photos --hostname photos@%h
celery -A app.worker worker --pool solo --queues review --hostname review@%h

"solo" means one job at a time, so the AI models are loaded once and stay in memory.
"""

from functools import lru_cache

from celery.signals import setup_logging, worker_ready
from prometheus_client import start_http_server

from app import config
from app.ai_client import AiClient
from app.database import Database
from app.jobs import TASK, CeleryJobs, send_unfinished
from app.runner import Runner
from app.steps.embed import load_clip
from app.steps.faces import find_faces
from app.steps.picture import open_camera
from app.storage import Storage
from app.watch import set_up_logs

jobs = CeleryJobs()
celery = jobs.celery


@lru_cache(maxsize=1)
def runner() -> Runner:
    database = Database()
    return Runner(database, Storage(), load_clip, find_faces, AiClient(database), open_camera)


@celery.task(name=TASK)
def work_on_album(album_id: str) -> None:
    runner().run(album_id)


@setup_logging.connect
def use_our_logs(**_: object) -> None:
    """Celery leaves the logs alone when something answers this signal."""
    set_up_logs()


@worker_ready.connect
def go_on(**_: object) -> None:
    if config.settings.metrics_port:
        start_http_server(config.settings.metrics_port, config.settings.metrics_host)
    send_unfinished(runner().database, jobs)
