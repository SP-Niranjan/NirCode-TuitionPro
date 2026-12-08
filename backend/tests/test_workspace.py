import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from workspace.auth_security import new_session_tokens

from workspace.models import AuditEvent, Centre, Membership

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reset_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.parametrize("role,status", [("administrator", 200), ("teacher", 403), ("accountant", 403)])
def test_cross_tenant_and_role_permissions(django_user_model, role, status):
    user = django_user_model.objects.create_user(username="synthetic")
    centre = Centre.objects.create(name="Synthetic Centre", slug="one")
    other = Centre.objects.create(name="Other Centre", slug="two")
    hidden = Centre.objects.create(name="Archived Centre", slug="three", is_active=False)
    Membership.objects.create(user=user, centre=centre, role=role)
    Membership.objects.create(user=user, centre=hidden, role=role)
    client = APIClient()
    assert client.get("/api/me/").status_code == 401
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_session_tokens(user)['access']}")
    assert [item["id"] for item in client.get("/api/me/").json()["centres"]] == [str(centre.id)]
    assert client.get(f"/api/centres/{centre.id}/").json()["role"] == role
    for invisible in (other, hidden):
        assert client.get(f"/api/centres/{invisible.id}/").status_code == 404
        assert client.patch(f"/api/centres/{invisible.id}/", {"name": "Denied"}, format="json").status_code == 404
    assert client.patch(f"/api/centres/{centre.id}/", {"name": "Renamed"}, format="json").status_code == status
    assert AuditEvent.objects.filter(centre=centre, action="centre.rename").count() == (status == 200)
    Membership.objects.filter(user=user, centre=centre).delete()
    assert client.get(f"/api/centres/{centre.id}/").status_code == 404


def test_platform_user_can_manage_active_centres(django_user_model):
    user = django_user_model.objects.create_superuser(username="platform")
    centre = Centre.objects.create(name="Synthetic Centre", slug="one")
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_session_tokens(user)['access']}")
    assert client.get(f"/api/centres/{centre.id}/").json()["role"] == "super_admin"
    assert client.patch(f"/api/centres/{centre.id}/", {"name": "   "}, format="json").status_code == 400


def test_auth_lifecycle_with_csrf(django_user_model):
    credentials = {"username": "synthetic", "password": "Synthetic!test-only-42"}
    django_user_model.objects.create_user(**credentials)
    client = APIClient(enforce_csrf_checks=True)
    csrf = client.get("/api/auth/csrf/").json()["csrfToken"]
    assert client.post("/api/auth/login/", credentials, format="json").status_code == 403
    assert client.post("/api/auth/login/", credentials, format="json", HTTP_X_CSRFTOKEN=csrf,
                       HTTP_ORIGIN="https://untrusted.example").status_code == 403
    response = client.post("/api/auth/login/", credentials, format="json", HTTP_X_CSRFTOKEN=csrf)
    assert response.status_code == 200
    assert set(response.json()) == {"access"}
    old_cookie = response.cookies["tuitionpro_refresh"]
    assert old_cookie["httponly"] and old_cookie["samesite"] == "Strict"
    assert client.get("/api/me/", HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}").status_code == 200
    refreshed = client.post("/api/auth/refresh/", HTTP_X_CSRFTOKEN=csrf)
    assert refreshed.status_code == 200
    new_cookie = refreshed.cookies["tuitionpro_refresh"].value
    assert old_cookie.value != new_cookie
    client.cookies["tuitionpro_refresh"] = old_cookie.value
    assert client.post("/api/auth/refresh/", HTTP_X_CSRFTOKEN=csrf).status_code == 401
    client.cookies["tuitionpro_refresh"] = new_cookie
    assert client.post("/api/auth/logout/").status_code == 403
    assert client.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=csrf).status_code == 204
    client.cookies["tuitionpro_refresh"] = new_cookie
    assert client.post("/api/auth/refresh/", HTTP_X_CSRFTOKEN=csrf).status_code == 401


def test_login_rate_limit():
    client = APIClient()
    for _ in range(15):
        assert client.post("/api/auth/login/", {}, format="json").status_code == 400
    assert client.post("/api/auth/login/", {}, format="json").status_code == 429
