import pytest
from django.db import OperationalError


def test_liveness_has_no_database_dependency(client):
    response = client.get("/health/live/")
    assert response.json() == {"status": "ok"}
    assert "no-store" in response["Cache-Control"]
    assert client.post("/health/live/").status_code == 405
    assert client.get("/health/live/", HTTP_HOST="other.invalid").status_code == 400


@pytest.mark.django_db
def test_readiness_checks_database_without_disclosing_errors(client, monkeypatch):
    assert client.get("/health/ready/").json() == {"status": "ok"}

    def unavailable():
        raise OperationalError("private detail")

    monkeypatch.setattr("config.health.connection.cursor", unavailable)
    response = client.get("/health/ready/")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert "no-store" in response["Cache-Control"]
