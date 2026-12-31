import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import FakeEmbedder, jpg, zip_of

from app.main import create_app

FILES = {
    "1.jpg": jpg("haldi", "2026:02:10 10:40:00"),
    "2.jpg": jpg("haldi", "2026:02:10 10:40:03"),
    "3.jpg": jpg("shaadi", "2026:02:11 19:00:00"),
    "notes.pdf": b"%PDF-1.7",
}


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def client(tmp_path: Path, embedder: FakeEmbedder) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path, lambda: embedder)) as client:
        yield client


def upload(client: TestClient, files: dict[str, bytes] = FILES) -> str:
    response = client.post("/albums", files={"file": ("a.zip", zip_of(files))})
    assert response.status_code == 202
    return response.json()["album_id"]


def wait(client: TestClient, album_id: str) -> dict:
    for _ in range(200):
        status = client.get(f"/albums/{album_id}/status").json()
        if status["state"] != "running":
            return status
        time.sleep(0.02)
    raise AssertionError("The album did not finish")


def test_a_zip_becomes_sorted_photos(client: TestClient) -> None:
    album_id = upload(client)
    status = wait(client, album_id)
    photos = client.get(f"/albums/{album_id}/photos").json()

    assert status["state"] == "ready"
    assert [item["file_name"] for item in status["skipped"]] == ["notes.pdf"]
    assert [photo["ceremony"] for photo in photos] == ["haldi", "haldi", "shaadi"]
    assert [photo["is_spare"] for photo in photos] == [False, True, False]
    image = client.get(f"/albums/{album_id}/photos/1/image")
    assert image.headers["content-type"] == "image/jpeg"


@pytest.mark.parametrize("step", ["clean", "ceremony"])
def test_a_correction_stays_after_a_rerun(client: TestClient, step: str) -> None:
    album_id = upload(client)
    wait(client, album_id)
    url = f"/albums/{album_id}/photos/3"
    assert client.patch(url, json={"ceremony": "reception"}).status_code == 200

    client.post(f"/albums/{album_id}/rerun", params={"from_step": step})
    wait(client, album_id)

    corrected = client.get(f"/albums/{album_id}/photos").json()[2]
    assert (corrected["ceremony"], corrected["ceremony_source"]) == ("reception", "user")


def test_a_rerun_reuses_saved_embeddings(client: TestClient, embedder: FakeEmbedder) -> None:
    album_id = upload(client)
    wait(client, album_id)
    client.post(f"/albums/{album_id}/rerun", params={"from_step": "clean"})
    assert wait(client, album_id)["state"] == "ready"
    assert embedder.photos_seen == 3


def test_continues_from_the_last_finished_step_after_a_restart(tmp_path: Path) -> None:
    class Crash(BaseException):
        """Like the app being stopped: no error handling gets to run."""

    class Stopped(FakeEmbedder):
        def texts(self, texts: list[str]) -> None:
            raise Crash

    with TestClient(create_app(tmp_path, Stopped)) as client:
        album_id = upload(client)
        time.sleep(0.5)
        status = client.get(f"/albums/{album_id}/status").json()
        assert (status["state"], status["done_steps"]) == ("running", ["clean", "embed"])

    embedder = FakeEmbedder()
    with TestClient(create_app(tmp_path, lambda: embedder)) as client:
        assert wait(client, album_id)["state"] == "ready"
    assert embedder.photos_seen == 0


def test_a_failed_step_is_reported_and_can_be_tried_again(tmp_path: Path) -> None:
    embedders = [None, FakeEmbedder(), FakeEmbedder()]
    with TestClient(create_app(tmp_path, lambda: embedders.pop(0))) as client:
        album_id = upload(client)
        status = wait(client, album_id)
        assert (status["state"], status["step"]) == ("failed", "embed")
        assert client.post(f"/albums/{album_id}/rerun").status_code == 202
        assert wait(client, album_id)["state"] == "ready"


def test_bad_requests_are_refused(client: TestClient) -> None:
    bad = client.post("/albums", files={"file": ("a.zip", b"hello")})
    assert (bad.status_code, bad.json()["detail"]) == (400, "This is not a valid ZIP file.")
    assert client.get("/albums/missing/status").status_code == 404

    album_id = upload(client)
    wait(client, album_id)
    url = f"/albums/{album_id}/photos"
    assert client.patch(f"{url}/99", json={"ceremony": "haldi"}).status_code == 404
    assert client.patch(f"{url}/1", json={"ceremony": "birthday"}).status_code == 422
    assert client.get(f"{url}/99/image").status_code == 404
