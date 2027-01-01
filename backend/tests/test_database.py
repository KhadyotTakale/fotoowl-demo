"""What PostgreSQL does for us: one job at a time, search by meaning, and no lost changes."""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from app.database import Database
from app.models import FaceRef, Look
from app.tables import PHOTO_NUMBERS


@pytest.fixture
def album_id(database: Database) -> str:
    database.create_album("a1")
    database.set_state("a1", "ready")
    return "a1"


def length_one(vectors: np.ndarray) -> np.ndarray:
    return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype(np.float32)


def test_only_one_of_twenty_requests_starts_the_job(database: Database, album_id: str) -> None:
    with ThreadPoolExecutor(20) as threads:
        started = list(threads.map(lambda _: database.start(album_id, "build"), range(20)))
    assert started.count(True) == 1
    assert database.status(album_id).state == "running"


def test_starting_again_from_a_step_forgets_only_the_later_ones(
    database: Database, album_id: str
) -> None:
    for step in ("clean", "embed", "embed", "ceremony"):
        database.mark_done(album_id, step)
    database.start(album_id, "embed", forget=["embed", "ceremony", "people"])
    assert database.status(album_id).done_steps == ["clean"]


def test_search_gives_the_same_order_as_numpy(database: Database, album_id: str) -> None:
    random = np.random.default_rng(1)
    vectors = length_one(random.normal(size=(50, PHOTO_NUMBERS)))
    wanted = length_one(random.normal(size=(1, PHOTO_NUMBERS)))[0]
    ids = list(range(1, 51))
    database.save_embeddings(album_id, ids, vectors)

    saved_ids, saved = database.embeddings(album_id)
    assert saved_ids == ids
    assert np.array_equal(saved, vectors)

    likeness = vectors @ wanted
    expected = [ids[i] for i in np.argsort(-likeness) if likeness[i] >= 0]
    found = database.search_photos(album_id, wanted, at_least=0)
    assert [photo_id for photo_id, _ in found] == expected
    assert found[0][1] == pytest.approx(float(likeness.max()), abs=1e-5)


def test_search_stays_inside_the_album(database: Database, album_id: str) -> None:
    database.create_album("b2")
    vector = length_one(np.ones((1, PHOTO_NUMBERS)))
    database.save_embeddings("b2", [7], vector)
    assert database.search_photos(album_id, vector[0], at_least=0) == []


def test_faces_come_back_in_order_and_an_album_may_have_none(
    database: Database, album_id: str
) -> None:
    assert database.face_numbers(album_id)[0] == []
    refs = [FaceRef(photo_id=1, face=0), FaceRef(photo_id=1, face=1), FaceRef(photo_id=2, face=0)]
    numbers = np.eye(3, 128, dtype=np.float32)
    database.save_face_numbers(album_id, refs, numbers)
    assert database.face_numbers(album_id)[0] == refs
    assert np.array_equal(database.face_numbers(album_id)[1], numbers)


def test_work_on_one_album_waits_but_other_albums_do_not(database: Database) -> None:
    order: list[str] = []

    def work(album_id: str) -> None:
        with database.one_at_a_time("work", album_id):
            order.append(album_id)

    with ThreadPoolExecutor(2) as threads:
        with database.one_at_a_time("work", "a1"):
            same = threads.submit(work, "a1")
            threads.submit(work, "b2").result(timeout=5)
            order.append("first is done")
        same.result(timeout=5)
    assert order == ["b2", "first is done", "a1"]


def test_an_empty_list_of_reviews_removes_the_old_ones(database: Database, album_id: str) -> None:
    look = Look(page=1, look=1, score=5, reason="Good.", fix="", picture="a.jpg")
    database.replace_reviews(album_id, [look], 1)
    assert database.reviews(album_id) == [look]
    database.replace_reviews(album_id, [], None)
    assert database.reviews(album_id) == []
