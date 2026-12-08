import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction

from students.models import AcademicOption, Batch, Guardian, Student
from workspace.models import Centre, Membership

if settings.ENVIRONMENT != "test":
    raise RuntimeError("Use config.test_settings and a disposable local tuitionpro_test database.")

password = os.environ["TUITIONPRO_E2E_PASSWORD"]
with transaction.atomic():
    east, _ = Centre.objects.update_or_create(slug="e2e-east", defaults={"name": "East Centre"})
    west, _ = Centre.objects.update_or_create(slug="e2e-west", defaults={"name": "West Centre"})
    for username, role, centres in [
        ("e2e_admin", Membership.Role.ADMINISTRATOR, [east, west]),
        ("e2e_teacher", Membership.Role.TEACHER, [east]),
    ]:
        user, _ = get_user_model().objects.get_or_create(username=username)
        user.set_password(password)
        user.save()
        for centre in centres:
            Membership.objects.update_or_create(user=user, centre=centre, defaults={"role": role})

    batch, _ = Batch.objects.get_or_create(centre=west, name="Synthetic Billing Batch", defaults={
        "days": "1", "start_time": "16:00", "end_time": "17:00",
    })
    learner, _ = Student.objects.update_or_create(centre=west, admission_fingerprint="synthetic-billing-learner", defaults={
        "full_name": "Synthetic Billing Learner", "date_of_birth": "2016-02-02", "gender": "Not specified",
        "school_name": "Synthetic School", "standard": "4", "admission_date": "2023-01-01",
        "board": AcademicOption.objects.get(centre=west, kind="board", name="CBSE"),
        "medium": AcademicOption.objects.get(centre=west, kind="medium", name="Tamil"),
        "batch": batch, "address": "Synthetic address",
    })

    Guardian.objects.update_or_create(student=learner, position=0, defaults={
        "name": "Synthetic Billing Guardian", "relationship": "Parent", "phone": "+12025550123",
    })
