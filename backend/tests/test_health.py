from conftest import StartApp
from fastapi.testclient import TestClient


def test_health_says_ok(start_app: StartApp) -> None:
    response = TestClient(start_app()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
