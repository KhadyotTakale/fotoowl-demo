from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_says_ok(tmp_path: Path) -> None:
    response = TestClient(create_app(tmp_path)).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
