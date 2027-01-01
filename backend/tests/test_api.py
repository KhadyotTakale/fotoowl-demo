import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import StartApp
from fastapi.testclient import TestClient
from helpers import FakeEmbedder, jpg, zip_of

from app.database import Database
from app.jobs import send_unfinished
from app.models import Box
from app.steps.faces import FoundFace

FILES = {
    "1.jpg": jpg("haldi", "2026:02:10 10:40:00"),
    "2.jpg": jpg("haldi", "2026:02:10 10:40:03"),
    "3.jpg": jpg("shaadi", "2026:02:11 19:00:00"),
    "notes.pdf": b"%PDF-1.7",
}


def one_face(image: object) -> list[FoundFace]:
    return [FoundFace(Box(x=0.4, y=0.3, w=0.2, h=0.3))]


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def client(start_app: StartApp, embedder: FakeEmbedder) -> Iterator[TestClient]:
    with TestClient(start_app(lambda: embedder, one_face)) as client:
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


def test_continues_from_the_last_finished_step_after_a_restart(
    start_app: StartApp, database: Database
) -> None:
    class Crash(BaseException):
        """Like the app being stopped: no error handling gets to run."""

    class Stopped(FakeEmbedder):
        def texts(self, texts: list[str]) -> None:
            raise Crash

    with TestClient(start_app(Stopped, one_face)) as client:
        album_id = upload(client)
        time.sleep(0.5)
        status = client.get(f"/albums/{album_id}/status").json()
        assert (status["state"], status["done_steps"]) == ("running", ["clean", "embed"])

    embedder = FakeEmbedder()
    app = start_app(lambda: embedder, one_face)
    send_unfinished(database, app.state.jobs)
    with TestClient(app) as client:
        assert wait(client, album_id)["state"] == "ready"
    assert embedder.photos_seen == 0


def test_a_failed_step_is_reported_and_can_be_tried_again(start_app: StartApp) -> None:
    embedders = [None, FakeEmbedder(), FakeEmbedder()]
    with TestClient(start_app(lambda: embedders.pop(0), one_face)) as client:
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


def test_an_album_is_made_even_without_an_ai(client: TestClient) -> None:
    album_id = upload(client)
    wait(client, album_id)
    assert client.get(f"/albums/{album_id}").status_code == 404

    assert client.post(f"/albums/{album_id}/build").status_code == 202
    assert wait(client, album_id)["state"] == "ready"

    album = client.get(f"/albums/{album_id}").json()
    assert (album["version"], album["planned_by"]) == (1, "rules")
    assert [page["ceremony"] for page in album["pages"]] == ["haldi", "shaadi"]
    assert all(page["placements"] for page in album["pages"])


def test_a_failed_build_keeps_the_last_good_album(
    start_app: StartApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = start_app(FakeEmbedder, one_face)
    with TestClient(app) as client:
        album_id = upload(client)
        wait(client, album_id)
        client.post(f"/albums/{album_id}/build")
        wait(client, album_id)
        monkeypatch.setattr("app.runner.plan_story", None)

        client.post(f"/albums/{album_id}/build")
        assert wait(client, album_id)["state"] == "failed"
        assert client.get(f"/albums/{album_id}").json()["version"] == 1


def test_photos_can_be_uploaded_without_a_zip(client: TestClient) -> None:
    same_name = [("file", ("a.jpg", jpg("haldi"))), ("file", ("a.jpg", jpg("shaadi")))]
    album_id = client.post("/albums", files=same_name).json()["album_id"]
    assert wait(client, album_id)["state"] == "ready"
    assert len(client.get(f"/albums/{album_id}/photos").json()) == 2

    mixed = [("file", ("a.jpg", jpg())), ("file", ("b.zip", zip_of(FILES)))]
    assert client.post("/albums", files=mixed).status_code == 400


def test_the_sample_wedding_always_carries_its_credit(client: TestClient, tmp_path: Path) -> None:
    assert client.get("/sample").json()["photos"] == 0
    assert client.post("/sample").status_code == 404

    (tmp_path / "demo.zip").write_bytes(zip_of({"1.jpg": jpg(), "2.jpg": jpg("shaadi")}))
    assert client.get("/sample").json()["photos"] == 2
    album_id = client.post("/sample").json()["album_id"]
    status = wait(client, album_id)
    assert status["credit"]["author"] == "Goutam1962"
    assert (status["has_album"], client.get("/sample").json()["album_id"]) == (False, None)

    client.post(f"/albums/{album_id}/build")
    assert wait(client, album_id)["has_album"] is True
    assert client.get("/sample").json()["album_id"] == album_id


def test_only_broken_photos_are_explained(client: TestClient) -> None:
    status = wait(client, upload(client, {"1.jpg": b"not a photo"}))
    assert status["state"] == "failed"
    assert "could be opened" in status["error"]


def test_heic_photos_are_explained(client: TestClient) -> None:
    sent = [("file", ("a.heic", b"x")), ("file", ("b.heic", b"x"))]
    response = client.post("/albums", files=sent)
    assert response.status_code == 400
    assert "HEIC" in response.json()["detail"]
