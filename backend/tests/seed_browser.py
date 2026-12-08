import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction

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
