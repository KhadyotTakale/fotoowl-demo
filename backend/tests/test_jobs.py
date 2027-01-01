"""The real queue: a message goes through Redis and a Celery worker does the work."""

import time
import uuid
from collections.abc import Iterator

import pytest
from celery import Celery
from celery.contrib.testing.worker import start_worker
from conftest import StartApp
from fastapi.testclient import TestClient
from helpers import jpg, zip_of

from app import config, jobs
from app.database import Database
from app.jobs import CeleryJobs, make_celery, queue_for


@pytest.fixture
def celery(monkeypatch: pytest.MonkeyPatch) -> Iterator[Celery]:
    """Queues of its own, so a worker of the app never takes a job from a test."""
    mark = uuid.uuid4().hex[:8]
    monkeypatch.setattr(jobs, "PHOTO_QUEUE", f"test-photos-{mark}")
    monkeypatch.setattr(jobs, "REVIEW_QUEUE", f"test-review-{mark}")
    celery = make_celery(config.settings.redis_url.get_secret_value())
    yield celery
    with celery.connection_for_write() as connection:
        for name in (jobs.PHOTO_QUEUE, jobs.REVIEW_QUEUE):
            connection.default_channel.queue_delete(name)


def test_a_job_goes_through_redis_to_a_worker(celery: Celery) -> None:
    done: list[str] = []

    @celery.task(name=jobs.TASK)
    def work(album_id: str) -> None:
        done.append(album_id)

    sender = CeleryJobs(celery)
    sender.check()
    sender.send("a1", None)
    sender.send("b2", jobs.REVIEW)

    queues = [jobs.PHOTO_QUEUE]
    with start_worker(celery, pool="solo", perform_ping_check=False, queues=queues):
        for _ in range(100):
            if done:
                break
            time.sleep(0.05)
    assert done == ["a1"]  # the art director's job waits in the other queue


def test_the_art_director_has_its_own_queue() -> None:
    assert queue_for(jobs.REVIEW) == "review"
    assert {queue_for(step) for step in (None, *jobs.STEPS, jobs.BUILD, jobs.PRINT)} == {"photos"}


def test_an_album_does_not_wait_forever_when_the_queue_is_down(
    start_app: StartApp, database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = start_app()

    def down(*_: object) -> None:
        raise ConnectionError

    monkeypatch.setattr(app.state.jobs, "send", down)
    sent = {"file": ("a.zip", zip_of({"1.jpg": jpg()}))}
    response = TestClient(app).post("/albums", files=sent)
    assert response.status_code == 503
    assert database.unfinished_albums() == []


def test_a_job_that_is_sent_twice_does_nothing_the_second_time(
    start_app: StartApp, database: Database
) -> None:
    app = start_app()
    database.create_album("a1")
    database.set_state("a1", "ready")
    app.state.jobs.runner.run("a1")
    status = database.status("a1")
    assert (status.state, status.done_steps) == ("ready", [])
