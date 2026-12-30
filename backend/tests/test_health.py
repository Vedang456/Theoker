from fastapi.testclient import TestClient

from main import app


def test_health():
    # "localhost" because other host names are refused while auth is off.
    client = TestClient(app, base_url="http://localhost")

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
