"""Tests use a real PostgreSQL, Redis and S3 server, but never the app's own data."""

import os
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import psycopg
import pytest
from fastapi import FastAPI
from helpers import FakeEmbedder, ThreadJobs, no_ai
from sqlalchemy import make_url, text

from app import config
from app.ai_client import AiClient, Asker
from app.database import Database
from app.main import create_app
from app.prepare import update_tables
from app.runner import Runner
from app.steps.embed import Embedder
from app.steps.faces import FaceFinder
from app.steps.picture import OpenCamera, open_camera
from app.storage import Storage
from app.tables import metadata

StartApp = Callable[..., FastAPI]


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """An empty database for this test run, made by the real migrations."""
    url = make_url(config.settings.database_url.get_secret_value())
    name = f"test_{os.getpid()}_{uuid.uuid4().hex[:6]}"
    admin = url.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as db:
        db.execute(f"CREATE DATABASE {name}")
    try:
        test_url = url.set(database=name).render_as_string(hide_password=False)
        update_tables(test_url)
        yield test_url
    finally:
        with psycopg.connect(admin, autocommit=True) as db:
            db.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def shared_database(database_url: str) -> Iterator[Database]:
    database = Database(database_url)
    yield database
    database.engine.dispose()


@pytest.fixture
def database(shared_database: Database) -> Iterator[Database]:
    yield shared_database
    names = ", ".join(table.name for table in metadata.sorted_tables)
    with shared_database.engine.begin() as db:
        db.execute(text(f"TRUNCATE {names} CASCADE"))


@pytest.fixture(scope="session")
def shared_storage() -> Iterator[Storage]:
    storage = Storage(f"test-{uuid.uuid4().hex[:12]}")
    storage.make_bucket()
    yield storage
    storage.delete_bucket()


@pytest.fixture
def storage(shared_storage: Storage) -> Iterator[Storage]:
    yield shared_storage
    found = shared_storage.s3.list_objects_v2(Bucket=shared_storage.bucket).get("Contents", [])
    for item in found:
        shared_storage.s3.delete_object(Bucket=shared_storage.bucket, Key=item["Key"])


@pytest.fixture
def start_app(database: Database, storage: Storage, tmp_path: Path) -> Iterator[StartApp]:
    """The API with a worker beside it. Both stop at the end of the test."""
    started: list[ThreadJobs] = []

    def start(
        load_embedder: Callable[[], Embedder] = FakeEmbedder,
        find_faces: FaceFinder = lambda image: [],
        askers: tuple[Asker, Asker] = (no_ai, no_ai),
        camera: OpenCamera = open_camera,
    ) -> FastAPI:
        ai = AiClient(database, *askers)
        runner = Runner(database, storage, load_embedder, find_faces, ai, camera)
        started.append(ThreadJobs(runner))
        return create_app(database, storage, started[-1], load_embedder, askers, tmp_path)

    yield start
    for jobs in started:
        jobs.stop()
