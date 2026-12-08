from django.conf import settings
from django.db import models
from students.models import Batch, STANDARDS, Student


class Session(models.Model):
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    batch_name = models.CharField(max_length=80)

    class Meta:
        ordering = ["date", "start_time", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["batch", "date", "start_time"], name="attendance_unique_session"),
            models.CheckConstraint(condition=models.Q(end_time__gt=models.F("start_time")), name="attendance_valid_timings"),
        ]


class Record(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        LEAVE = "leave", "Leave"

    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="records")
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="attendance_records")
    status = models.CharField(max_length=7, choices=Status)
    standard = models.CharField(max_length=3, choices=STANDARDS)
    remarks = models.CharField(max_length=500, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["session", "student"], name="attendance_unique_student_session"),
            models.CheckConstraint(condition=models.Q(status__in=["present", "absent", "late", "leave"]), name="attendance_valid_status"),
        ]


class Correction(models.Model):
    record = models.ForeignKey(Record, on_delete=models.PROTECT, related_name="corrections")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    reason = models.CharField(max_length=240)
    before = models.JSONField()
    after = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
