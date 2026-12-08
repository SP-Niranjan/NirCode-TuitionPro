import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from billing.models import MonthlyBill
from notifications.models import Template
from test_billing import enrol, operator
from workspace.models import Centre

pytestmark = pytest.mark.django_db


def test_bulk_notification_query_budget(django_user_model):
    centre = Centre.objects.create(name="Synthetic Performance", slug="performance")
    _, client = operator(django_user_model, centre, "administrator")
    today = timezone.localdate()
    sources = []
    for index in range(10):
        student = enrol(centre, f"Synthetic Student {index}")
        guardian = student.guardians.get()
        guardian.phone = "+12025550123"
        guardian.save(update_fields=["phone"])
        bill = MonthlyBill.objects.create(student=student, period=today.replace(day=1),
                                          due_on=today, academic_year="2025-2026", base_total="125")
        sources.append({"source": str(bill.pk)})
    template = Template.objects.get(centre=centre, category="fee", language="en")
    with CaptureQueriesContext(connection) as count:
        response = client.post(f"/api/centres/{centre.pk}/notifications/prepare/",
                               {"kind": "pending", "template": template.pk, "items": sources}, format="json")
    assert response.status_code == 200
    assert len(response.json()["prepared"]) == 10
    print(f"Bulk prepare: {len(count)} SQL statements for 10 drafts.")
    assert len(count) <= 15
