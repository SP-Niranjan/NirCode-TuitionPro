import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import close_old_connections
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from config.logging_filters import RedactRequest
from test_billing import enrol, operator
from workspace.auth_security import new_session_tokens
from workspace.models import Centre

pytestmark = pytest.mark.django_db


def authorize(client, token):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")


def test_invalid_credentials_disabled_accounts_expiry_and_password_change(django_user_model):
    user = django_user_model.objects.create_user(username="synthetic", password="Synthetic password initial 403!")
    client = APIClient()
    assert client.post("/api/auth/login/", {"username": user.username, "password": "wrong"}, format="json").status_code == 401
    issued = new_session_tokens(user)
    access = AccessToken(issued["access"])
    access.set_exp(lifetime=timedelta(seconds=-60))
    authorize(client, str(access))
    assert client.get("/api/me/").status_code == 401
    authorize(client, issued["access"])
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert client.get("/api/me/").status_code == 401
    client.cookies["tuitionpro_refresh"] = issued["refresh"]
    assert client.post("/api/auth/refresh/").status_code == 401
    user.is_active = True
    user.save(update_fields=["is_active"])
    new = "Different synthetic credential 831!"
    assert client.post("/api/auth/password/", {"current_password": "wrong", "new_password": new}, format="json").status_code == 400
    assert client.post("/api/auth/password/", {"current_password": "Synthetic password initial 403!",
                                               "new_password": "password"}, format="json").status_code == 400
    assert client.post("/api/auth/password/", {"current_password": "Synthetic password initial 403!",
                                               "new_password": new}, format="json").status_code == 204
    assert client.get("/api/me/").status_code == 401
    client.cookies["tuitionpro_refresh"] = issued["refresh"]
    assert client.post("/api/auth/refresh/").status_code == 401
    assert client.post("/api/auth/login/", {"username": user.username, "password": new}, format="json").status_code == 200


@pytest.mark.django_db(transaction=True)
def test_refresh_rotation_is_single_use_and_logout_revokes_access(django_user_model):
    user = django_user_model.objects.create_user(username="synthetic-rotation")
    issued = new_session_tokens(user)

    def refresh(_):
        close_old_connections()
        try:
            client = APIClient()
            client.cookies["tuitionpro_refresh"] = issued["refresh"]
            reply = client.post("/api/auth/refresh/")
            return reply.status_code, reply.json()
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(refresh, range(2)))
    assert sorted(status for status, _ in results) == [200, 401]
    fresh_access = next(body["access"] for status, body in results if status == 200)
    client = APIClient()
    authorize(client, fresh_access)
    assert client.get("/api/me/").status_code == 200
    client.cookies["tuitionpro_refresh"] = issued["refresh"]
    assert client.post("/api/auth/logout/").status_code == 204
    assert client.get("/api/me/").status_code == 401


def test_origin_rules_and_request_log_redaction(settings):
    settings.CORS_ALLOWED_ORIGINS = ["https://trusted.example"]
    client = APIClient()
    headers = {"HTTP_ACCESS_CONTROL_REQUEST_METHOD": "POST"}
    assert client.options("/api/auth/login/", HTTP_ORIGIN="https://trusted.example", **headers).headers.get(
        "access-control-allow-origin",
    ) == "https://trusted.example"
    assert "access-control-allow-origin" not in client.options(
        "/api/auth/login/", HTTP_ORIGIN="https://untrusted.example", **headers,
    ).headers
    record = logging.LogRecord("django.server", logging.ERROR, __file__, 1, "Request %s", ("synthetic-sensitive",), None)
    record.status_code = 400
    assert RedactRequest().filter(record)
    assert record.getMessage() == "HTTP request status=400"


def test_foreign_centre_access_matrix(django_user_model):
    mine = Centre.objects.create(name="Synthetic One", slug="security-one")
    other = Centre.objects.create(name="Synthetic Other", slug="security-other")
    _, actor = operator(django_user_model, mine, "administrator")
    student = enrol(other, "Synthetic Private Learner")
    base = f"/api/centres/{other.pk}/"
    routes = [
        ("get", "", {}), ("patch", "", {"name": "Denied"}),
        ("post", "students/search/", {"q": student.code}), ("get", f"students/{student.pk}/", {}),
        ("get", f"students/{student.pk}/photo/", {}), ("delete", f"students/{student.pk}/photo/", {}),
        ("post", "students/export/xlsx/", {}), ("post", "students/export/csv/", {}),
        ("get", "billing/rules/", {}), ("post", "billing/runs/", {"period": "2026-01-01"}),
        ("get", f"billing/students/{student.pk}/", {}), ("post", f"billing/students/{student.pk}/payments/", {}),
        ("post", "attendance/sessions/", {}), ("post", "attendance/reports/export/xlsx/", {}),
        ("post", "notifications/history/", {}), ("get", f"notifications/guardians/{student.pk}/overdue/", {}),
        ("post", "analytics/dashboard/", {}), ("post", "analytics/reports/register/export/csv/", {}),
    ]
    for verb, path, body in routes:
        result = getattr(actor, verb)(base + path, body, format="json")
        assert result.status_code == 404, (verb, path, result.status_code)
    own = f"/api/centres/{mine.pk}/"
    assert actor.get(own + f"students/{student.pk}/photo/").status_code == 404
    assert actor.get(own + f"billing/students/{student.pk}/").status_code == 404
    assert actor.post(own + "analytics/reports/register/", {"student": str(student.pk)}, format="json").json()["count"] == 0
