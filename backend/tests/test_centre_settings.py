import pytest

from test_billing import enrol, operator, payment_data, run
from test_students import jpeg_upload
from workspace.models import AuditEvent, Centre, Membership

pytestmark = pytest.mark.django_db


def test_centre_settings_and_staff_are_scoped(django_user_model):
    centre = Centre.objects.create(name="Synthetic Centre", slug="staff-centre")
    other = Centre.objects.create(name="Other Synthetic Centre", slug="other-staff")
    _, manager = operator(django_user_model, centre, "administrator")
    _, teacher = operator(django_user_model, centre, "teacher")
    foreign, _ = operator(django_user_model, other, "accountant")
    foreign_member = Membership.objects.get(user=foreign, centre=other)
    base = f"/api/centres/{centre.pk}/"
    assert teacher.get(base + "settings/").status_code == 403
    assert manager.get(f"/api/centres/{other.pk}/settings/").status_code == 404
    assert manager.patch(base + "settings/", {"payment_methods": []}, format="json").status_code == 400
    assert manager.patch(base + "settings/", {"academic_year": "2025-2026", "payment_methods": ["cash"]},
                         format="json").status_code == 200
    assert manager.delete(base + f"staff/{foreign_member.pk}/").status_code == 404
    data = {"username": "synthetic-staff", "password": "Synthetic staff test-only 430!", "role": "accountant"}
    assert manager.post(base + "staff/", data | {"role": "administrator"}, format="json").status_code == 400
    member = manager.post(base + "staff/", data, format="json")
    assert member.status_code == 201
    assert "password" not in member.json()
    assert manager.post(base + "staff/", data, format="json").status_code == 400
    assert manager.delete(base + f"staff/{member.json()['id']}/").status_code == 204
    assert AuditEvent.objects.filter(centre=centre, action="centre.staff.revoke").exists()

    student = enrol(centre, "Synthetic Learner")
    run(manager, base + "billing/", "2024-01-01")
    assert student.bills.get().academic_year == "2025-2026"
    ledger = base + f"billing/students/{student.pk}/payments/"
    assert manager.post(ledger, payment_data(method="upi"), format="json").status_code == 400
    assert manager.post(ledger, payment_data(method="cash"), format="json").status_code == 201


def test_logo_uses_authorized_private_storage(django_user_model, settings, tmp_path, django_capture_on_commit_callbacks):
    settings.STUDENT_PHOTO_ROOT = tmp_path
    centre = Centre.objects.create(name="Synthetic Centre", slug="logo-centre")
    other = Centre.objects.create(name="Other Synthetic Centre", slug="other-logo")
    _, manager = operator(django_user_model, centre, "administrator")
    _, teacher = operator(django_user_model, centre, "teacher")
    _, stranger = operator(django_user_model, other, "administrator")
    url = f"/api/centres/{centre.pk}/logo/"
    assert teacher.post(url, {"photo": jpeg_upload()}, format="multipart").status_code == 403
    assert manager.post(url, {"photo": jpeg_upload()}, format="multipart").status_code == 201
    assert teacher.get(url).headers["Content-Type"] == "image/jpeg"
    assert stranger.get(url).status_code == 404
    centre.refresh_from_db()
    path = tmp_path / centre.logo_key
    assert path.exists()
    with django_capture_on_commit_callbacks(execute=True):
        assert manager.delete(url).status_code == 204
    assert not path.exists() and manager.get(url).status_code == 404
