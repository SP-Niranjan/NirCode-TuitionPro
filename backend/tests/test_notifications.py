from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from attendance.models import Record, Session
from billing.models import MonthlyBill
from notifications.models import Notice, Template
from notifications.services import phone_number
from test_billing import enrol, operator, payment_data
from workspace.models import Centre, Membership

pytestmark = pytest.mark.django_db


@pytest.fixture
def messaging(django_user_model):
    centre = Centre.objects.create(name="Synthetic Notifications", slug="notifications")
    student = enrol(centre, "Synthetic Learner")
    guardian = student.guardians.get()
    guardian.phone = "+12025550123"
    guardian.save(update_fields=["phone"])
    _, admin = operator(django_user_model, centre, "administrator")
    teacher_user, teacher = operator(django_user_model, centre, "teacher")
    _, accountant = operator(django_user_model, centre, "accountant")
    student.batch.teacher = Membership.objects.get(user=teacher_user, centre=centre)
    student.batch.save(update_fields=["teacher"])
    return centre, student, guardian, admin, teacher, accountant, f"/api/centres/{centre.pk}/notifications/"


def template(centre, category, language="en"):
    return Template.objects.get(centre=centre, category=category, language=language)


def bill(student, period=None, due=None, total="552.15"):
    today = timezone.localdate()
    return MonthlyBill.objects.create(student=student, period=period or today.replace(day=1),
                                      due_on=due or today, academic_year="2025-2026", base_total=total)


def prepare(client, path, kind, template_id, source, **values):
    return client.post(path + "prepare/", {"kind": kind, "template": template_id,
                                            "items": [{"source": str(source)}], **values}, format="json")


@pytest.mark.parametrize("raw,digits", [
    ("98765 43210", "919876543210"), ("09876543210", "919876543210"),
    ("+91 (98765) 43210", "919876543210"), ("001-202-555-0123", "12025550123"),
])
def test_phone_format(raw, digits):
    assert phone_number(raw) == digits


@pytest.mark.parametrize("raw", ["123", "1234567890", "+91 1234567890", "+44 ext42", "+00000000000"])
def test_invalid_number(raw):
    with pytest.raises(ValidationError):
        phone_number(raw)


def test_dynamic_fee_preview_duplicate_history_and_manual_transition(messaging):
    centre, student, guardian, admin, _, accountant, path = messaging
    current = bill(student)
    today = timezone.localdate()
    earlier = bill(student, period=(today.replace(day=1) - timedelta(days=1)).replace(day=1),
                   due=today - timedelta(days=15), total="99.90")
    for kind, expected in [("monthly", current.pk), ("previous", earlier.pk), ("overdue", earlier.pk), ("upcoming", current.pk)]:
        rows = accountant.post(path + "candidates/", {"kind": kind}, format="json")
        assert rows.status_code == 200, rows.data
        assert [x["source"] for x in rows.json()["results"]] == [str(expected)]
    t = template(centre, "fee", "ta")
    result = prepare(accountant, path, "pending", t.pk, current.pk)
    assert result.status_code == 200, result.data
    draft = result.json()["prepared"][0]
    assert "₹552.15" in draft["message"] and "வணக்கம்" in draft["message"]
    assert draft["phone"] == guardian.phone and draft["status"] == "prepared" and not draft["duplicate"]
    duplicate = prepare(accountant, path, "pending", t.pk, current.pk).json()["prepared"][0]
    assert duplicate["id"] == draft["id"] and duplicate["duplicate"] and Notice.objects.count() == 1
    url = path + f"history/{draft['id']}/"
    assert admin.post(url + "sent/", {"reviewed": True}, format="json").status_code == 400
    assert admin.post(url + "open/", {"reviewed": False}, format="json").status_code == 400
    opened = admin.post(url + "open/", {"reviewed": True}, format="json").json()
    parsed = urlsplit(opened["url"])
    assert (parsed.netloc, parsed.path) == ("wa.me", "/12025550123")
    assert "%20" in opened["url"] and parse_qs(parsed.query)["text"] == [draft["message"]]
    assert opened["status"] == "opened" and opened["sent_at"] is None and opened["delivered_at"] is None
    sent = admin.post(url + "sent/", {"reviewed": True}, format="json").json()
    assert sent["status"] == "sent" and sent["initiated_by"] and sent["delivered_at"] is None
    assert admin.post(url + "delivered/", {}, format="json").status_code == 404
    history = admin.post(path + "history/", {"q": "Synthetic", "student": str(student.pk),
                                            "date_from": today.isoformat(), "status": "sent"}, format="json").json()
    assert history["count"] == 1 and "message" not in history["results"][0] and "phone" not in history["results"][0]


def test_credentials_of_recipient_and_source_must_remain_current(messaging):
    centre, student, guardian, admin, _, _, path = messaging
    current = bill(student)
    draft = prepare(admin, path, "pending", template(centre, "fee").pk, current.pk).json()["prepared"][0]
    url = path + f"history/{draft['id']}/open/"
    payment_path = f"/api/centres/{centre.pk}/billing/students/{student.pk}/payments/"
    payment = admin.post(payment_path, payment_data(amount="20.15"), format="json")
    assert payment.status_code == 201
    assert admin.post(url, {"reviewed": True}, format="json").status_code == 400
    updated = prepare(admin, path, "pending", template(centre, "fee").pk, current.pk).json()["prepared"][0]
    assert "₹532.00" in updated["message"] and updated["duplicate"]
    confirmation = prepare(admin, path, "payment", template(centre, "payment").pk, payment.json()["id"]).json()["prepared"][0]
    assert "₹20.15" in confirmation["message"] and payment.json()["receipt"] in confirmation["message"]
    guardian.phone = "+12025550124"
    guardian.save(update_fields=["phone"])
    assert admin.post(path + f"history/{updated['id']}/open/", {"reviewed": True}, format="json").status_code == 400


def test_attendance_templates_bulk_and_cross_tenant_roles(messaging):
    centre, student, _, admin, teacher, accountant, path = messaging
    today = timezone.localdate()
    session = Session.objects.create(batch=student.batch, date=today, start_time="16:00", end_time="17:00",
                                     batch_name=student.batch.name)
    first = Record.objects.create(session=session, student=student, standard="4", status="absent")
    other = Centre.objects.create(name="Foreign Synthetic", slug="notices-other")
    foreign_student = enrol(other, "Foreign Synthetic Learner")
    foreign_session = Session.objects.create(batch=foreign_student.batch, date=today, start_time="16:00", end_time="17:00",
                                             batch_name=foreign_student.batch.name)
    foreign = Record.objects.create(session=foreign_session, student=foreign_student, standard="4", status="absent")
    t = template(centre, "attendance", "ta")
    assert accountant.post(path + "candidates/", {"kind": "absent"}, format="json").status_code == 403
    assert teacher.post(path + "candidates/", {"kind": "pending"}, format="json").status_code == 403
    assert teacher.get(path + f"guardians/{foreign_student.pk}/absent/").status_code == 404
    assert teacher.patch(path + f"templates/{t.pk}/", {"active": False}, format="json").status_code == 403
    bulk = prepare(teacher, path, "absent", t.pk, first.pk,
                   items=[{"source": str(first.pk)}, {"source": str(foreign.pk)}])
    assert bulk.status_code == 200, bulk.data
    assert len(bulk.json()["skipped"]) == len(bulk.json()["prepared"]) == 1
    draft = bulk.json()["prepared"][0]
    assert "வரவில்லை" in draft["message"]
    assert accountant.get(path + f"history/{draft['id']}/").status_code == 404
    summary = prepare(teacher, path, "summary", template(centre, "attendance").pk, student.pk).json()["prepared"][0]
    assert "Absent 1" in summary["message"] and "0.00%" in summary["message"]
    first.status = "late"
    first.version += 1
    first.save(update_fields=["status", "version"])
    late = prepare(teacher, path, "late", template(centre, "attendance").pk, first.pk).json()["prepared"][0]
    assert "Late" in late["message"]
    assert admin.post(path + f"history/{draft['id']}/open/", {"reviewed": True}, format="json").status_code == 400
    student.batch.teacher = None
    student.batch.save(update_fields=["teacher"])
    assert teacher.get(path + f"history/{draft['id']}/").status_code == 404


def test_admin_template_validation_and_deactivation(messaging):
    centre, student, _, admin, _, accountant, path = messaging
    data = {"name": "Synthetic custom", "category": "announcement", "language": "en",
            "body": "Hello {guardian_name}, notice for {student_name}.", "active": True}
    for bad in ("{{ student_name }}", "{student.__class__}", "{pending_amount}", "{student_name"):
        assert admin.post(path + "templates/", data | {"body": bad}, format="json").status_code == 400
    assert accountant.post(path + "templates/", data, format="json").status_code == 403
    result = admin.post(path + "templates/", data, format="json")
    assert result.status_code == 201, result.data
    template_id = result.json()["id"]
    assert prepare(admin, path, "announcement", template_id, student.pk).json()["prepared"][0]["message"].startswith("Hello Synthetic Guardian")
    assert admin.patch(path + f"templates/{template_id}/", {"active": False}, format="json").status_code == 200
    assert prepare(admin, path, "announcement", template_id, student.pk).status_code == 404
    assert Template.objects.filter(centre=centre).count() == 7
