"""Logs, metrics and the health check."""

import json
import logging

import pytest
from conftest import StartApp
from fastapi.testclient import TestClient
from helpers import jpg, zip_of
from test_api import wait

from app.watch import JsonLines, about


def lines(caplog: pytest.LogCaptureFixture) -> list[dict]:
    return [json.loads(line) for line in caplog.text.splitlines()]


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.handler.setFormatter(JsonLines())
    caplog.set_level(logging.INFO)
    return caplog


def test_one_album_can_be_followed_through_the_logs(
    start_app: StartApp, logs: pytest.LogCaptureFixture
) -> None:
    with TestClient(start_app()) as client:
        sent = {"file": ("bride-priya.zip", zip_of({"priya.jpg": jpg()}))}
        album_id = client.post("/albums", files=sent).json()["album_id"]
        wait(client, album_id)
        client.post(f"/albums/{album_id}/build", headers={"X-Request-ID": "from-the-screen"})
        wait(client, album_id)

    mine = [line for line in lines(logs) if line.get("album_id") == album_id]
    steps = [line["step"] for line in mine if line["message"] == "step finished"]
    assert steps == ["clean", "embed", "ceremony", "repeats", "faces", "people", "build"]
    asked = next(line for line in mine if line["message"] == "request")
    assert (asked["route"], asked["request_id"]) == ("/albums/{album_id}/build", "from-the-screen")
    assert "priya" not in logs.text


def test_an_error_shows_its_kind_and_place_but_not_its_text(
    logs: pytest.LogCaptureFixture,
) -> None:
    with about(album_id="a1"):
        try:
            raise ValueError("key=secret")
        except ValueError:
            logging.getLogger("app").exception("It stopped")
    [line] = lines(logs)
    assert (line["error"], line["album_id"], line["level"]) == ("ValueError", "a1", "error")
    assert "test_watch.py" in line["at"][0]
    assert "secret" not in logs.text


def test_metrics_count_by_route_and_not_by_album(start_app: StartApp) -> None:
    client = TestClient(start_app())
    response = client.get("/albums/missing/photos")
    assert len(response.headers["x-request-id"]) == 16
    found = client.get("/metrics").text
    assert 'route="/albums/{album_id}/photos",status="404"' in found
    assert "missing" not in found


def test_ready_names_the_service_that_is_down(
    start_app: StartApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = start_app()
    client = TestClient(app)
    assert client.get("/health/ready").json() == {"database": "ok", "queue": "ok", "photos": "ok"}

    def down() -> None:
        raise ConnectionError

    monkeypatch.setattr(app.state.jobs, "check", down)
    response = client.get("/health/ready")
    assert (response.status_code, response.json()["queue"]) == (503, "ConnectionError")
