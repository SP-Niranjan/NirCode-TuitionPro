import uuid

from django.db import models
from django.db.models.functions import Lower

from workspace.models import Centre, Membership

STANDARDS = [(value, value) for value in ("LKG", "UKG", *(str(n) for n in range(1, 13)))]
DEFAULT_OPTIONS = {"board": ("Matriculation", "CBSE", "State Board"), "medium": ("Tamil", "English")}


class AcademicOption(models.Model):
    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    kind = models.CharField(max_length=6, choices=[("board", "Board"), ("medium", "Medium")])
    name = models.CharField(max_length=80)

    class Meta:
        constraints = [
            models.UniqueConstraint("centre", "kind", Lower("name"), name="unique_academic_option"),
            models.CheckConstraint(condition=models.Q(kind__in=DEFAULT_OPTIONS), name="valid_academic_kind"),
        ]


class Batch(models.Model):
    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    days = models.CharField(max_length=13)
    start_time = models.TimeField()
    end_time = models.TimeField()
    teacher = models.ForeignKey(Membership, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [
            models.UniqueConstraint("centre", Lower("name"), name="unique_batch_name"),
            models.CheckConstraint(condition=models.Q(end_time__gt=models.F("start_time")), name="batch_end_after_start"),
        ]


def student_code():
    return f"STU-{uuid.uuid4().hex[:16].upper()}"


class Student(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        DISCONTINUED = "discontinued", "Discontinued"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    code = models.CharField(max_length=20, default=student_code, unique=True, editable=False)
    admission_fingerprint = models.CharField(max_length=64, editable=False)
    full_name = models.CharField(max_length=160)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=32)
    school_name = models.CharField(max_length=160)
    standard = models.CharField(max_length=3, choices=STANDARDS)
    board = models.ForeignKey(AcademicOption, on_delete=models.PROTECT, related_name="+")
    medium = models.ForeignKey(AcademicOption, on_delete=models.PROTECT, related_name="+")
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT)
    admission_date = models.DateField()
    address = models.CharField(max_length=500)
    status = models.CharField(max_length=12, choices=Status, default=Status.ACTIVE)
    remarks = models.CharField(max_length=1000, blank=True)
    archived_at = models.DateTimeField(null=True, editable=False)
    photo_key = models.CharField(max_length=180, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name", "id"]
        indexes = [
            models.Index(fields=["centre", "archived_at", "full_name"]),
            models.Index(fields=["centre", "standard", "status"]),
            models.Index(fields=["centre", "admission_date"], name="students_centre_admission_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["centre", "admission_fingerprint"], name="unique_student_admission"),
            models.CheckConstraint(condition=models.Q(standard__in=[value for value, _ in STANDARDS]), name="valid_student_standard"),
            models.CheckConstraint(condition=models.Q(status__in=["active", "inactive", "discontinued"]), name="valid_student_status"),
            models.CheckConstraint(condition=models.Q(admission_date__gte=models.F("date_of_birth")), name="admission_after_birth"),
            models.CheckConstraint(condition=models.Q(archived_at__isnull=True) | models.Q(status="discontinued"), name="archived_student_discontinued"),
        ]


class Guardian(models.Model):
    student = models.ForeignKey(Student, related_name="guardians", on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    relationship = models.CharField(max_length=50)
    phone = models.CharField(max_length=16)
    alternative_phone = models.CharField(max_length=16, blank=True)
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["student", "position"], name="unique_guardian_position")]


class PhotoDeletion(models.Model):
    object_key = models.CharField(max_length=180, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
