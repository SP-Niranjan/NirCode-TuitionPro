import csv
import io
from datetime import datetime, timedelta

import pytest
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from attendance.models import Record, Session
from billing.models import Payment
from notifications.models import Notice, Template
from reporting.reports import REPORTS
from test_billing import enrol, operator, payment_data, run
from workspace.models import Centre, Membership

pytestmark = pytest.mark.django_db


@pytest.fixture
def reporting(django_user_model):
    centre = Centre.objects.create(name="Synthetic Analytics", slug="analytics")
    _, admin = operator(django_user_model, centre, "administrator")
    teacher_user, teacher = operator(django_user_model, centre, "teacher")
    _, accountant = operator(django_user_model, centre, "accountant")
    student = enrol(centre, "=Synthetic Analyst")
    student.batch.teacher = Membership.objects.get(centre=centre, user=teacher_user)
    student.batch.save(update_fields=["teacher"])
    other = Centre.objects.create(name="Synthetic Foreign", slug="analytics-foreign")
    foreign_student = enrol(other, "Synthetic Foreign")
    return centre, student, other, foreign_student, admin, teacher, accountant, f"/api/centres/{centre.pk}/"


def post(client, path, data=None):
    result = client.post(path, data or {}, format="json")
    assert result.status_code == 200, getattr(result, "data", None)
    return result.json()


def metrics(rows):
    return {item["label"]: item["value"] for item in rows}


def local_time(year, month, day):
    return timezone.make_aware(datetime(year, month, day, 12))


def test_collection_dates_and_bill_cohorts_are_distinct(reporting):
    centre, student, _, _, admin, _, _, path = reporting
    base = path + "billing/"
    ledger = base + f"students/{student.pk}/"
    report = path + "analytics/reports/"
    run(admin, base, "2024-01-01")
    for kind, amount in (("discount", "20"), ("concession", "30.10")):
        reply = admin.post(ledger + f"bills/{student.bills.get().pk}/adjust/",
                           {"kind": kind, "amount": amount, "reason": "Synthetic"}, format="json")
        assert reply.status_code == 201
    partial = admin.post(ledger + "payments/", payment_data(amount="200.25", paid_on="2024-01-15"), format="json")
    assert partial.status_code == 201
    february = run(admin, base, "2024-02-01")
    assert february["created"] == 1
    advance = admin.post(ledger + "payments/", payment_data(amount="1000", paid_on="2024-02-12", method="bank"), format="json")
    assert advance.status_code == 201
    reversal = admin.post(ledger + f"payments/{partial.json()['id']}/reverse/", {"reason": "Synthetic"}, format="json")
    assert reversal.status_code == 200
    Payment.objects.filter(pk=partial.json()["id"]).update(reversed_at=local_time(2024, 2, 15))

    january = post(admin, report + "cash_month/", {"month": "2024-01-01"})
    assert metrics(january["summary"]) == {"Received": "200.25", "Reversed": "0.00", "Net collections": "200.25"}
    feb = {"date_from": "2024-02-01", "date_to": "2024-02-29"}
    details = post(admin, report + "collections/", feb | {"sort": "net"})
    assert [row["net"] for row in details["results"]] == ["-200.25", "1000.00"]
    assert metrics(details["summary"])["Net collections"] == "799.75"
    annual = post(admin, report + "cash_year/", {})
    assert annual["results"][0]["net"] == "1000.00"
    feb_bills = post(admin, report + "fees_standard/", {"month": "2024-02-01"})
    assert feb_bills["results"][0]["expected"] == "500.00" and feb_bills["results"][0]["allocated"] == "500.00"
    assert metrics(post(admin, report + "advances/")["summary"])["Total amount"] == "50.10"
    assert metrics(post(admin, report + "concessions/")["summary"])["Adjustment total"] == "50.10"
    assert metrics(post(admin, report + "reversals/", feb)["summary"])["Total amount"] == "200.25"
    overview = post(admin, path + "analytics/dashboard/", {"month": "2024-02-01"})
    assert metrics(overview["metrics"])["Monthly collected fees"] == "799.75"
    assert metrics(overview["metrics"])["Allocated to monthly bills"] == "500.00"

    csv_response = admin.post(report + "collections/export/csv/", feb | {"sort": "net"}, format="json")
    assert csv_response.status_code == 200
    csv_rows = list(csv.reader(io.StringIO(csv_response.content.decode("utf-8-sig"))))
    assert csv_rows[1][-1] == "-200.25" and ["Net collections", "799.75"] in csv_rows
    workbook = admin.post(report + "collections/export/xlsx/", feb | {"sort": "net"}, format="json")
    sheet = load_workbook(io.BytesIO(workbook.content), read_only=True).active
    workbook_rows = list(sheet.rows)
    student_column = [cell.value for cell in workbook_rows[0]].index("Student")
    assert csv_rows[1][student_column] == "'=Synthetic Analyst"
    assert [(row[student_column].value, row[student_column].data_type) for row in workbook_rows[1:3]] == [
        ("'=Synthetic Analyst", "s"), ("'=Synthetic Analyst", "s"),
    ]


def test_observed_dashboard_scope_and_attendance(reporting):
    centre, student, foreign, foreign_student, admin, teacher, accountant, path = reporting
    today = timezone.localdate()
    for index, status in enumerate(("present", "absent", "late", "leave")):
        session = Session.objects.create(batch=student.batch, date=today,
            start_time=f"{index + 10}:00", end_time=f"{index + 10}:30", batch_name=student.batch.name)
        Record.objects.create(student=student, session=session, status=status, standard=student.standard)
    session = Session.objects.create(batch=foreign_student.batch, date=today, start_time="10:00", end_time="11:00",
                                     batch_name=foreign_student.batch.name)
    Record.objects.create(student=foreign_student, session=session, status="present", standard=foreign_student.standard)
    notice = Notice.objects.create(centre=centre, student=student,
                          template=Template.objects.get(centre=centre, category="attendance", language="en"),
                          attendance_batch=student.batch, kind="absent", source="1", guardian_id_snapshot=1,
                          guardian_name="Synthetic", phone="12025550123", message="Synthetic", status="opened",
                          opened_at=timezone.now())
    Notice.objects.filter(pk=notice.pk).update(prepared_at=timezone.now() - timedelta(days=1))
    draft = post(teacher, path + "analytics/dashboard/")
    totals = metrics(draft["metrics"])
    assert totals["Total students"] == 1 and totals["Today present"] == 1 and totals["Today’s attendance rate"] == "66.67"
    assert "Monthly collected fees" not in totals and totals["Pending parent reminders"] == 1
    history = post(teacher, path + "analytics/reports/notification_activity/")
    assert metrics(history["summary"]) == {"Prepared": 1, "WhatsApp opened": 1, "Reported sent": 0, "Confirmed delivery": 0}
    only_today = post(teacher, path + "analytics/reports/notification_activity/", {"date_from": today.isoformat(), "date_to": today.isoformat()})
    assert only_today["count"] == 1
    assert metrics(only_today["summary"]) == {"Prepared": 0, "WhatsApp opened": 1, "Reported sent": 0, "Confirmed delivery": 0}
    assert post(teacher, path + "analytics/reports/attendance_history/", {"student": str(student.pk)})["count"] == 4
    assert post(admin, path + "analytics/reports/attendance_month/", {"batch": student.batch_id})["results"][0]["percentage"] == "66.67"
    assert teacher.post(path + "analytics/reports/collections/", {}, format="json").status_code == 403
    assert teacher.post(path + "analytics/reports/collections/export/xlsx/", {}, format="json").status_code == 403
    assert accountant.post(path + "analytics/reports/attendance_history/", {}, format="json").status_code == 403
    assert teacher.post(f"/api/centres/{foreign.pk}/analytics/dashboard/", {}, format="json").status_code == 404
    assert accountant.get("/api/platform/dashboard/").status_code == 403


def test_report_catalog_ranges_pagination_and_platform(reporting, django_user_model):
    centre, student, _, _, admin, _, _, path = reporting
    for index in range(21):
        enrol(centre, f"Synthetic learner {index:02d}")
    scope = path + "analytics/"
    report = scope + "reports/"
    assert len(admin.get(scope + "catalog/").json()["reports"]) == len(REPORTS)
    page = post(admin, report + "register/?page=2", {"sort": "full_name", "date_from": "2023-01-01",
                                                     "date_to": "2023-01-01"})
    assert page["count"] == 22 and len(page["results"]) == 2 and page["previous"]
    assert post(admin, report + "admissions/", {"academic_year": "2023-2024"})["count"] == 0
    assert admin.post(report + "register/", {"sort": "password"}, format="json").status_code == 400
    assert admin.post(report + "register/", {"date_from": "2024-03-01", "date_to": "2024-02-01"}, format="json").status_code == 400
    for _, kind in REPORTS.values():
        post(admin, report + kind + "/")
    platform = APIClient()
    platform.force_authenticate(django_user_model.objects.create_superuser(username="synthetic_platform"))
    result = platform.get("/api/platform/dashboard/")
    assert result.status_code == 200, result.data
    assert result.json()["centres"]["total"] == 2
