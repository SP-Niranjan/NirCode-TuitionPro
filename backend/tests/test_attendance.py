from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import IntegrityError, close_old_connections, transaction
from rest_framework.test import APIClient

from attendance.models import Correction, Record, Session
from attendance.services import notification_context, percentage
from test_billing import enrol, operator
from workspace.models import AuditEvent, Centre, Membership

pytestmark = pytest.mark.django_db
MONDAY = "2024-01-08"


@pytest.fixture
def attendance(django_user_model):
    centre = Centre.objects.create(name="Synthetic Attendance", slug="attendance")
    owner, admin = operator(django_user_model, centre, "administrator")
    teacher, teacher_api = operator(django_user_model, centre, "teacher")
    _, accountant = operator(django_user_model, centre, "accountant")
    student = enrol(centre, "Synthetic One")
    second = enrol(centre, "Synthetic Two", standard="5")
    batch = student.batch
    batch.teacher = Membership.objects.get(user=teacher, centre=centre)
    batch.save(update_fields=["teacher"])
    other_centre = Centre.objects.create(name="Synthetic Other", slug="other-attendance")
    foreign = enrol(other_centre, "Synthetic Foreign")
    path = f"/api/centres/{centre.pk}/attendance/"
    return admin, owner, teacher_api, accountant, student, second, foreign, path


def mark(client, path, student, **values):
    return client.post(path + "sessions/", {
        "batch": student.batch_id, "date": MONDAY,
        "marks": [{"student": str(student.pk), "status": "late", "remarks": "Synthetic timing"}],
        **values,
    }, format="json")


def test_individual_bulk_marks_and_database_uniqueness(attendance):
    admin, _, _, _, first, second, foreign, path = attendance
    result = mark(admin, path, first)
    assert result.status_code == 201, result.data
    assert result.json()["session"]["start_time"] == "16:00"
    assert mark(admin, path, first).status_code == 200
    assert mark(admin, path, foreign, batch=first.batch_id).status_code == 400
    assert mark(admin, path, first, date="2024-01-09").status_code == 400
    duplicate = {"student": str(first.pk), "status": "present"}
    assert mark(admin, path, first, marks=[duplicate, duplicate]).status_code == 400
    result = mark(admin, path, first, marks=[], all_present=True, standard="5")
    assert result.status_code == 201 and result.json()["created"] == 1
    assert Record.objects.get(student=first).status == "late"
    assert Record.objects.get(student=second).status == "present"
    with pytest.raises(IntegrityError), transaction.atomic():
        Record.objects.create(session=Session.objects.get(), student=first, status="absent", standard="4")
    alternative = mark(admin, path, first, start_time="18:00", end_time="19:00")
    assert alternative.status_code == 201 and Session.objects.count() == 2
    assert Record.objects.count() == 3
    first.standard = "6"
    first.save(update_fields=["standard"])
    current = admin.get(path + "sessions/", {"batch": first.batch_id, "date": MONDAY, "standard": "6"}).json()
    assert len(current["roster"]) == 1 and len(current["marks"]) == 2
    assert all(row["standard"] == "4" for row in current["marks"])


def test_roles_tenant_scope_history_and_corrections(attendance, django_user_model):
    admin, _, teacher, accountant, first, _, foreign, path = attendance
    other = enrol(first.centre, "Unassigned learner")
    other.batch = type(first.batch).objects.create(centre=first.centre, name="Unassigned", days="1",
                                                   start_time="15:00", end_time="16:00")
    other.save(update_fields=["batch"])
    assert mark(teacher, path, other).status_code == 404
    assert mark(teacher, path, first).status_code == 201
    assert mark(accountant, path, first).status_code == 403
    assert mark(admin, path, foreign).status_code == 404
    assert teacher.post(path + f"students/{foreign.pk}/", {}, format="json").status_code == 404
    assert mark(admin, path, other).status_code == 201
    hidden = Record.objects.get(student=other)
    assert teacher.get(path + f"records/{hidden.pk}/corrections/").status_code == 404
    record = Record.objects.get(student=first)
    route = path + f"records/{record.pk}/correct/"
    payload = {"status": "absent", "remarks": "Synthetic", "version": 1, "reason": "Updated register"}
    assert accountant.post(route, payload, format="json").status_code == 403
    assert teacher.post(route, payload | {"reason": ""}, format="json").status_code == 400
    assert teacher.post(route, payload, format="json").status_code == 200
    assert admin.post(route, payload, format="json").status_code == 409
    assert admin.post(route, payload | {"version": 2, "status": "leave"}, format="json").status_code == 200
    assert Correction.objects.filter(record=record).count() == 2
    assert AuditEvent.objects.filter(action="attendance.correct").count() == 2
    record.refresh_from_db()
    assert notification_context(record)["status"] == "leave"
    assert admin.get(path + f"records/{record.pk}/corrections/").json()[0]["after"]["status"] == "leave"
    history = teacher.post(path + f"students/{first.pk}/", {}, format="json").json()
    assert history["summary"]["leave"] == 1 and history["summary"]["percentage"] is None


def test_percentage_reports_exports_and_pagination(attendance):
    admin, _, _, _, first, second, _, path = attendance
    for offset, status in enumerate(["present", "late", "absent", "leave"]):
        assert mark(admin, path, first, date=["2024-01-08", "2024-01-15", "2024-01-22", "2024-01-29"][offset],
                    marks=[{"student": str(first.pk), "status": status}]).status_code == 201
    filters = {"date_from": "2024-01-01", "date_to": "2024-01-31", "batch": first.batch_id, "q": "Synthetic One"}
    for group in ("month", "day", "batch", "standard", "student"):
        reply = admin.post(path + "reports/", filters | {"group": group}, format="json")
        assert reply.status_code == 200, reply.data
        assert reply.json()["summary"]["percentage"] == "66.67"
        assert len(reply.json()["results"]) == (4 if group == "day" else 1)
    assert admin.post(path + "reports/export/csv/", filters, format="json").content.count(b"Synthetic One") == 4
    assert admin.post(path + "reports/export/xlsx/", filters | {"group": "month"}, format="json").content.startswith(b"PK")
    assert admin.post(path + "reports/", {"batch": first.batch_id + 1000}, format="json").json()["count"] == 0
    assert percentage({"present": 0, "late": 0, "absent": 1, "leave": 0})["percentage"] == "0.00"
    for index in range(17):
        enrol(first.centre, f"Synthetic extra {index}")
    assert mark(admin, path, second, marks=[], all_present=True).status_code == 201
    page = admin.post(path + "reports/?page=2", {}, format="json").json()
    assert page["count"] == 22 and len(page["results"]) == 2


@pytest.mark.django_db(transaction=True)
def test_concurrent_identical_marks(attendance):
    _, owner, _, _, first, _, _, path = attendance

    def request(_):
        close_old_connections()
        try:
            client = APIClient()
            client.force_authenticate(owner)
            return mark(client, path, first).status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(request, range(2))) == [200, 201]
    assert Session.objects.count() == Record.objects.count() == 1
