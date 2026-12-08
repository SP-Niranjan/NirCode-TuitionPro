import json

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from attendance.models import Record
from notifications.models import Template
from test_billing import payment_data, run
from workspace.models import Centre, Membership


def login(username, password):
    client = APIClient()
    response = client.post("/api/auth/login/", {"username": username, "password": password}, format="json")
    assert response.status_code == 200
    client.credentials(HTTP_AUTHORIZATION="Bearer " + response.json()["access"])
    return client


@pytest.mark.django_db
def test_complete_synthetic_centre_workflow(django_user_model, client):
    root = django_user_model.objects.create_superuser(username="workflow-platform")
    client.force_login(root)
    response = client.post(reverse("platform:workspace_centre_add"), {
        "name": "Synthetic Workflow Centre", "slug": "workflow", "is_active": "on",
        "payment_methods": json.dumps(["cash", "upi", "bank", "cheque"]),
    })
    assert response.status_code == 302
    centre = Centre.objects.get(slug="workflow")
    password = "Synthetic workflow account 460!"
    manager = django_user_model.objects.create_user(username="workflow-manager", password=password)
    response = client.post(reverse("platform:workspace_membership_add"), {
        "user": manager.pk, "centre": centre.pk, "role": "administrator",
    })
    assert response.status_code == 302
    admin = login(manager.username, password)
    centre_base = f"/api/centres/{centre.pk}/"
    staff = {}
    for role in ("teacher", "accountant"):
        response = admin.post(centre_base + "staff/", {
            "username": f"workflow-{role}", "password": password, "role": role,
        }, format="json")
        assert response.status_code == 201
        staff[role] = response.json()["id"]
    teacher, accountant = (login(f"workflow-{role}", password) for role in ("teacher", "accountant"))
    response = admin.post(centre_base + "catalog/batches/", {"name": "Synthetic Evening", "days": "1",
            "start_time": "16:00", "end_time": "17:00", "teacher": staff["teacher"]}, format="json")
    assert response.status_code == 201
    batch = response.json()["id"]
    setup = admin.get(centre_base + "catalog/").json()
    options = {item["name"]: item["id"] for item in setup["options"]}
    response = admin.post(centre_base + "students/", {
        "full_name": "Synthetic Workflow Learner", "date_of_birth": "2016-01-01", "gender": "Not specified",
        "school_name": "Synthetic School", "standard": "4", "board": options["CBSE"], "medium": options["Tamil"],
        "batch": batch, "admission_date": "2023-01-01", "address": "Synthetic",
        "guardians": [{"name": "Synthetic Guardian", "relationship": "Parent", "phone": "+12025550123"}],
    }, format="json")
    assert response.status_code == 201
    student = response.json()["id"]
    billing = centre_base + "billing/"
    ledger = billing + f"students/{student}/"
    rule = admin.post(billing + "rules/", {
        "name": "Synthetic individual fee", "kind": "monthly", "student": student,
        "starts_on": "2024-01-01", "amount": "500.00",
    }, format="json")
    assert rule.status_code == 201
    run(accountant, billing, "2024-01-01")
    partial = accountant.post(ledger + "payments/", payment_data(amount="100.25", method="cash"), format="json")
    assert partial.json()["outstanding_after"] == "399.75"
    advance = accountant.post(ledger + "payments/", payment_data(amount="600.00", method="bank"), format="json")
    assert advance.json()["unapplied"] == "200.25"
    assert admin.patch(billing + f"rules/{rule.json()['id']}/", {"amount": "600.00"}, format="json").status_code == 200
    run(accountant, billing, "2024-02-01")
    assert [row["total"] for row in admin.get(ledger).json()["bills"]] == ["500.00", "600.00"]

    attendance = centre_base + "attendance/"
    marked = teacher.post(attendance + "sessions/", {"batch": batch, "date": "2024-01-08",
                          "marks": [{"student": student, "status": "absent"}]}, format="json")
    assert marked.status_code == 201
    record = Record.objects.get(student_id=student)
    template = Template.objects.get(centre=centre, category="attendance", language="en")
    notice = teacher.post(centre_base + "notifications/prepare/", {"kind": "absent", "template": template.pk,
                          "items": [{"source": str(record.pk)}], "date_from": "2024-01-08", "date_to": "2024-01-08"},
                          format="json")
    assert notice.json()["prepared"][0]["status"] == "prepared"

    assert admin.post(ledger + f"payments/{partial.json()['id']}/reverse/", {"reason": "Synthetic correction"},
                     format="json").status_code == 200
    assert admin.get(ledger).json()["outstanding"] == "500.00"
    analytics = centre_base + "analytics/"
    dashboard = admin.post(analytics + "dashboard/", {"month": "2024-02-01"}, format="json").json()
    assert {row["label"]: row["value"] for row in dashboard["metrics"]}["Total outstanding fees"] == "500.00"
    csv = admin.post(analytics + "reports/collections/export/csv/", {"q": "Synthetic Workflow"}, format="json")
    assert csv.status_code == 200 and b"600.00" in csv.content
    excel = teacher.post(analytics + "reports/attendance_history/export/xlsx/", {"student": student}, format="json")
    assert excel.status_code == 200 and excel.content.startswith(b"PK")
    assert accountant.post("/api/auth/logout/").status_code == 204
    assert accountant.get(ledger).status_code == 401
    assert Membership.objects.filter(centre=centre).count() == 3
