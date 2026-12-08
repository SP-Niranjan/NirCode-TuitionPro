import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from django.db import close_old_connections
from rest_framework.test import APIClient

from billing.models import FeeRule, MonthlyBill, Payment
from students.models import AcademicOption, Batch, Guardian, Student
from workspace.models import AuditEvent, Centre, Membership

pytestmark = pytest.mark.django_db


def operator(users, centre, role):
    user = users.objects.create_user(username=str(uuid.uuid4()))
    Membership.objects.create(centre=centre, user=user, role=role)
    client = APIClient()
    client.force_authenticate(user)
    return user, client


def enrol(centre, name, standard="4", board="CBSE", medium="Tamil"):
    batch, _ = Batch.objects.get_or_create(centre=centre, name="Synthetic Evening", defaults={
        "days": "1", "start_time": "16:00", "end_time": "17:00",
    })
    student = Student.objects.create(
        centre=centre, full_name=name, date_of_birth="2016-02-02", gender="Not specified",
        school_name="Synthetic School", standard=standard, admission_date="2023-01-01",
        board=AcademicOption.objects.get(centre=centre, kind="board", name=board),
        medium=AcademicOption.objects.get(centre=centre, kind="medium", name=medium),
        batch=batch, address="Synthetic", admission_fingerprint=uuid.uuid4().hex,
    )
    Guardian.objects.create(student=student, name="Synthetic Guardian", relationship="Parent",
                            phone="5550001234", position=0)
    return student


@pytest.fixture
def billing(django_user_model):
    centre = Centre.objects.create(name="Synthetic Centre", slug="synthetic-billing")
    user, client = operator(django_user_model, centre, "administrator")
    student = enrol(centre, "Synthetic Learner")
    return centre, user, client, student, f"/api/centres/{centre.pk}/billing/"


def run(client, base, month, **values):
    response = client.post(base + "runs/", {"period": month, **values}, format="json")
    assert response.status_code == 201, response.data
    return response.json()


def payment_data(**values):
    return {"request_id": str(uuid.uuid4()), "paid_on": "2024-01-03", "amount": "200.25",
            "method": "upi", **values}


def test_default_rules_snapshots_and_duplicate_billing(billing):
    centre, _, client, student, base = billing
    matric = enrol(centre, "Synthetic Matric", "LKG", "Matriculation", "English")
    upper = enrol(centre, "Synthetic Upper", "8", "State Board")
    enrol(centre, "Synthetic Unpriced", "3", "State Board")
    first = run(client, base, "2024-01-01", due_day=31)
    assert (first["created"], first["unpriced"]) == (3, 1)
    assert dict(MonthlyBill.objects.values_list("student_id", "base_total")) == {
        matric.pk: Decimal("200"), upper.pk: Decimal("1000"), student.pk: Decimal("500"),
    }
    original = MonthlyBill.objects.get(student=student)
    assert original.due_on.isoformat() == "2024-01-31"

    default = FeeRule.objects.get(centre=centre, board=student.board)
    update = client.patch(base + f"rules/{default.pk}/", {"amount": "650.10"}, format="json")
    assert update.status_code == 200, update.data
    assert len(client.get(base + f"rules/{default.pk}/").json()) == 2
    replay = run(client, base, "2024-01-01")
    assert (replay["created"], replay["existing"]) == (0, 3)
    assert run(client, base, "2024-02-01", due_day=31)["created"] == 3
    assert MonthlyBill.objects.get(student=student, period="2024-02-01").base_total == Decimal("650.10")
    assert MonthlyBill.objects.get(student=student, period="2024-02-01").due_on.isoformat() == "2024-02-29"
    original.refresh_from_db()
    assert original.base_total == original.charges.get().amount == Decimal("500.00")


def test_scheduled_student_override_and_one_time_fee(billing):
    _, _, client, student, base = billing
    for name, kind, amount in (("Student override", "monthly", "300.10"), ("Materials", "one_time", "49.99")):
        response = client.post(base + "rules/", {
            "name": name, "kind": kind, "amount": amount, "starts_on": "2024-02-01",
            "student": str(student.pk), "academic_year": "2023-2024", "due_day": 15,
        }, format="json")
        assert response.status_code == 201, response.data
        assert client.get(base + f"rules/{response.json()['id']}/").json()[0]["snapshot"]["student"] == str(student.pk)
    run(client, base, "2024-01-01")
    run(client, base, "2024-02-01")
    run(client, base, "2024-03-01")
    assert list(student.bills.values_list("base_total", flat=True)) == [
        Decimal("500"), Decimal("350.09"), Decimal("300.10"),
    ]


def test_partial_advance_reversal_and_filtered_pending_totals(billing):
    _, _, client, student, base = billing
    ledger = base + f"students/{student.pk}/"
    run(client, base, "2024-01-01")
    bill = student.bills.get()
    adjusted = client.post(ledger + f"bills/{bill.pk}/adjust/", {
        "kind": "concession", "amount": "50.10", "reason": "Synthetic concession",
    }, format="json")
    assert adjusted.status_code == 201, adjusted.data
    first = payment_data(external_ref="SYNTHETIC-00001")
    posted = client.post(ledger + "payments/", first, format="json")
    assert posted.status_code == 201, posted.data
    assert posted.json()["outstanding_after"] == "249.65"
    assert client.post(ledger + "payments/", first, format="json").status_code == 200
    assert client.post(ledger + "payments/", first | {"amount": "210.00"}, format="json").status_code == 400
    assert client.post(ledger + "payments/", payment_data(external_ref="synthetic-00001"), format="json").status_code == 400

    run(client, base, "2024-02-01")
    pending = client.post(base + "pending/", {
        "period": "2024-02-01", "standard": "4", "q": "5550001234", "overdue": True,
    }, format="json")
    assert pending.status_code == 200, getattr(pending, "data", None)
    assert Decimal(pending.json()["total_outstanding"]) == Decimal("500")
    assert Decimal(pending.json()["results"][0]["previous_balance"]) == Decimal("249.65")
    assert client.post(base + "pending/export/csv/", {}, format="json").status_code == 200
    assert client.post(base + "pending/export/xlsx/", {}, format="json").content.startswith(b"PK")

    advance = client.post(ledger + "payments/", payment_data(amount="800.00", method="cash"), format="json")
    assert advance.status_code == 201, advance.data
    assert advance.json()["unapplied"] == "50.35"
    run(client, base, "2024-03-01")
    history = client.get(ledger).json()
    assert history["bills"][2]["outstanding"] == "449.65"
    assert history["credit"] == "0.00"
    reversed_payment = client.post(
        ledger + f"payments/{posted.json()['id']}/reverse/", {"reason": "Synthetic reversal"}, format="json",
    )
    assert reversed_payment.status_code == 200
    assert reversed_payment.json()["reversed_at"]
    assert client.get(ledger).json()["outstanding"] == "649.90"
    assert client.get(ledger + "?payment_month=2024-02-01").json()["payments"] == []
    assert AuditEvent.objects.filter(action="billing.payment.reverse").count() == 1


def test_scope_and_adjustment_limits(billing, django_user_model):
    centre, _, client, student, base = billing
    foreign = Centre.objects.create(name="Foreign Synthetic", slug="foreign-billing")
    foreign_student = enrol(foreign, "Other Synthetic")
    foreign_rule = FeeRule.objects.filter(centre=foreign).first()
    assert client.get(base + f"students/{foreign_student.pk}/").status_code == 404
    assert client.patch(base + f"rules/{foreign_rule.pk}/", {"amount": "100"}, format="json").status_code == 404
    invalid_student = client.post(base + "rules/", {
        "name": "Invalid scope", "kind": "monthly", "amount": "100", "starts_on": "2024-02-01",
        "student": str(foreign_student.pk),
    }, format="json")
    assert invalid_student.status_code == 400
    _, teacher = operator(django_user_model, centre, "teacher")
    assert teacher.get(base + "setup/").status_code == 403
    _, accountant = operator(django_user_model, centre, "accountant")
    assert accountant.get(base + "rules/").status_code == 403
    run(accountant, base, "2024-01-01")
    path = base + f"students/{student.pk}/"
    assert accountant.post(path + "payments/", payment_data(amount="2.00"), format="json").status_code == 201
    payment = Payment.objects.get()
    assert accountant.post(path + f"payments/{payment.pk}/reverse/", {"reason": "Denied"}, format="json").status_code == 403
    bill = student.bills.get()
    assert client.post(path + f"bills/{bill.pk}/adjust/", {
        "kind": "discount", "amount": "500", "reason": "Too large",
    }, format="json").status_code == 400


@pytest.mark.django_db(transaction=True)
def test_concurrent_payment_retries_allocate_once(billing):
    _, user, client, student, base = billing
    run(client, base, "2024-01-01")
    path = base + f"students/{student.pk}/payments/"
    payload = payment_data(amount="300.00")

    def send():
        close_old_connections()
        try:
            worker = APIClient()
            worker.force_authenticate(user)
            return worker.post(path, payload, format="json").status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as workers:
        statuses = list(workers.map(lambda _: send(), range(2)))
    assert sorted(statuses) == [200, 201]
    assert Payment.objects.count() == 1
    assert Payment.objects.get().allocations.get().amount == Decimal("300.00")
