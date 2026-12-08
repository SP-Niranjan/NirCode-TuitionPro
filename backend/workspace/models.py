import uuid

from django.conf import settings
from django.db import models


def available_payment_methods():
    return ["cash", "upi", "bank", "cheque"]


class Centre(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    is_active = models.BooleanField(default=True)
    address = models.CharField(max_length=500, blank=True)
    contact_phone = models.CharField(max_length=24, blank=True)
    academic_year = models.CharField(max_length=9, blank=True)
    payment_methods = models.JSONField(default=available_payment_methods)
    logo_key = models.CharField(max_length=180, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        ADMINISTRATOR = "administrator", "Centre administrator"
        TEACHER = "teacher", "Teacher"
        ACCOUNTANT = "accountant", "Accountant"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    centre = models.ForeignKey(Centre, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, choices=Role)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "centre"], name="unique_centre_member"),
            models.CheckConstraint(
                condition=models.Q(role__in=["administrator", "teacher", "accountant"]),
                name="valid_centre_role",
            ),
        ]

    def __str__(self):
        return f"{self.user} / {self.centre}"


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    centre = models.ForeignKey(Centre, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=60)
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["centre", "occurred_at"])]

class LoginSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True)


class LoginWindow(models.Model):
    client_key = models.CharField(primary_key=True, max_length=64)
    started_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField()
