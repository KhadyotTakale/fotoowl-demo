"""Sends long work to the workers. The API never does it by itself."""

from typing import Protocol

from celery import Celery

from app import config
from app.database import Database

STEPS = ("clean", "embed", "ceremony", "repeats", "faces", "people")
BUILD = "build"
REVIEW = "review"
PRINT = "print"

# The art director mostly waits for the online AI, so nobody else should wait for it.
PHOTO_QUEUE = "photos"
REVIEW_QUEUE = "review"
TASK = "work_on_album"


class Jobs(Protocol):
    def send(self, album_id: str, step: str | None) -> None: ...
    def check(self) -> None: ...


def queue_for(step: str | None) -> str:
    return REVIEW_QUEUE if step == REVIEW else PHOTO_QUEUE


def make_celery(redis_url: str) -> Celery:
    celery = Celery("wedding-album", broker=redis_url)
    celery.conf.update(
        task_default_queue=PHOTO_QUEUE,
        task_ignore_result=True,  # results are in PostgreSQL
        # A job leaves the queue when it is finished, not when it starts. If a worker stops in the
        # middle, the job is given out again. Every step is saved, so it continues from there.
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        broker_transport_options={
            "visibility_timeout": config.JOB_LOST_SECONDS,
            "socket_connect_timeout": config.CONNECT_SECONDS,
        },
        broker_connection_retry_on_startup=True,
        worker_hijack_root_logger=False,
    )
    return celery


class CeleryJobs:
    """The message holds only the album's ID. What to do next is in the database."""

    def __init__(self, celery: Celery | None = None) -> None:
        self.celery = celery or make_celery(config.settings.redis_url.get_secret_value())

    def send(self, album_id: str, step: str | None) -> None:
        self.celery.send_task(
            TASK, [album_id], queue=queue_for(step), retry_policy={"max_retries": 1}
        )

    def check(self) -> None:
        with self.celery.connection_for_write() as connection:
            connection.ensure_connection(max_retries=1, timeout=config.CONNECT_SECONDS)


def send_unfinished(database: Database, jobs: Jobs) -> None:
    """Work that was stopped goes on. Sending a job twice is harmless, see Runner.run."""
    for album_id in database.unfinished_albums():
        status = database.status(album_id)
        if status:
            jobs.send(album_id, status.step)
