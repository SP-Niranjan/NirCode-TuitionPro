from django.conf import settings
from django.db import models

from students.models import Batch, Student
from workspace.models import Centre


class Kind(models.TextChoices):
    MONTHLY = "monthly", "Monthly fee"
    PENDING = "pending", "Pending fee"
    OVERDUE = "overdue", "Overdue fee"
    PREVIOUS = "previous", "Previous month outstanding"
    UPCOMING = "upcoming", "Upcoming due date"
    PAYMENT = "payment", "Payment confirmation"
    ABSENT = "absent", "Absent student"
    LATE = "late", "Late attendance"
    SUMMARY = "summary", "Attendance summary"
    ANNOUNCEMENT = "announcement", "Custom announcement"


class Template(models.Model):
    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=12, choices=[
        ("fee", "Fee"), ("attendance", "Attendance"), ("payment", "Payment"), ("announcement", "Announcement"),
    ])
    language = models.CharField(max_length=2, choices=[("en", "English"), ("ta", "Tamil")])
    body = models.CharField(max_length=1500)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "pk"]
        constraints = [models.UniqueConstraint(fields=["centre", "name"], name="notification_template_name")]


class Notice(models.Model):
    class Status(models.TextChoices):
        PREPARED = "prepared", "Prepared"
        OPENED = "opened", "WhatsApp opened"
        SENT = "sent", "Manually reported sent"
        DELIVERED = "delivered", "Delivery confirmed"

    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    student = models.ForeignKey(Student, on_delete=models.PROTECT)
    template = models.ForeignKey(Template, on_delete=models.PROTECT)
    attendance_batch = models.ForeignKey(Batch, null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=Kind)
    source = models.CharField(max_length=110)
    facts = models.JSONField(default=dict)
    guardian_id_snapshot = models.PositiveBigIntegerField()
    guardian_name = models.CharField(max_length=160)
    phone = models.CharField(max_length=15)
    message = models.CharField(max_length=2000)
    prepared_at = models.DateTimeField(auto_now_add=True)
    prepared_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    opened_at = models.DateTimeField(null=True)
    initiated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    sent_at = models.DateTimeField(null=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    delivered_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.PREPARED)

    class Meta:
        ordering = ["-prepared_at", "-pk"]
        indexes = [
            models.Index(fields=["centre", "prepared_at"]),
            models.Index(fields=["centre", "student", "kind", "source", "phone"]),
        ]
        constraints = [models.CheckConstraint(
            condition=(
                models.Q(status="prepared", opened_at__isnull=True, sent_at__isnull=True, delivered_at__isnull=True)
                | models.Q(status="opened", opened_at__isnull=False, sent_at__isnull=True, delivered_at__isnull=True)
                | models.Q(status="sent", opened_at__isnull=False, sent_at__isnull=False, delivered_at__isnull=True)
                | models.Q(status="delivered", sent_at__isnull=False, delivered_at__isnull=False)
            ), name="notification_status_timestamps",
        )]
