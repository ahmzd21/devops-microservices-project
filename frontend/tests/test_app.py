import requests
from app import app


def test_health_endpoint():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json()["service"] == "frontend"


def test_homepage_survives_backend_outage(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("backend down")

    monkeypatch.setattr(requests, "get", fail)
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"Product service is temporarily unavailable" in response.data
