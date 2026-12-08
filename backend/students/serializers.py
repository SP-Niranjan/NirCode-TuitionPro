import hashlib
import re
import unicodedata

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from workspace.models import Membership
from .models import AcademicOption, Batch, Guardian, Student


def duplicate_constraint(error):
    return getattr(getattr(error.__cause__, "diag", None), "constraint_name", None)


class AcademicOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicOption
        fields = ["id", "kind", "name"]


class BatchSerializer(serializers.ModelSerializer):
    teacher_name = serializers.CharField(source="teacher.user.username", read_only=True, default="")
    teacher = serializers.PrimaryKeyRelatedField(queryset=Membership.objects.none(), allow_null=True, required=False)

    class Meta:
        model = Batch
        fields = ["id", "name", "days", "start_time", "end_time", "teacher", "teacher_name"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if centre := self.context.get("centre"):
            self.fields["teacher"].queryset = Membership.objects.filter(
                centre=centre, role=Membership.Role.TEACHER, user__is_active=True,
            )

    def validate_days(self, value):
        days = value.split(",")
        if len(days) != len(set(days)) or any(day not in "1234567" or len(day) != 1 for day in days):
            raise serializers.ValidationError("Choose one or more distinct weekdays.")
        return ",".join(sorted(days))

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start is not None and end is not None and start >= end:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs


def normalize_phone(value):
    compact = re.sub(r"[\s().-]", "", value)
    if not re.fullmatch(r"\+?[0-9]{7,15}", compact):
        raise serializers.ValidationError("Enter a phone number with 7 to 15 digits.")
    return compact


class GuardianSerializer(serializers.ModelSerializer):
    class Meta:
        model = Guardian
        fields = ["name", "relationship", "phone", "alternative_phone"]

    def validate_phone(self, value):
        return normalize_phone(value)

    def validate_alternative_phone(self, value):
        return normalize_phone(value) if value else ""


class StudentSerializer(serializers.ModelSerializer):
    guardians = GuardianSerializer(many=True, allow_empty=False, max_length=5)
    has_photo = serializers.SerializerMethodField()
    board_name = serializers.CharField(source="board.name", read_only=True)
    medium_name = serializers.CharField(source="medium.name", read_only=True)
    batch_name = serializers.CharField(source="batch.name", read_only=True)

    class Meta:
        model = Student
        fields = [
            "id", "code", "full_name", "date_of_birth", "gender", "school_name", "standard",
            "board", "board_name", "medium", "medium_name", "batch", "batch_name", "admission_date",
            "address", "status", "remarks", "guardians", "has_photo", "archived_at",
        ]
        read_only_fields = ["id", "code", "archived_at"]

    def get_has_photo(self, student):
        return bool(student.photo_key)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        centre = self.context["centre"]
        for field in ("board", "medium"):
            self.fields[field].queryset = AcademicOption.objects.filter(centre=centre, kind=field)
        self.fields["batch"].queryset = Batch.objects.filter(centre=centre)

    def validate(self, attrs):
        if self.instance and self.instance.archived_at:
            raise serializers.ValidationError("Archived students cannot be edited.")
        today = timezone.localdate()
        dob = attrs.get("date_of_birth", getattr(self.instance, "date_of_birth", None))
        admission = attrs.get("admission_date", getattr(self.instance, "admission_date", None))
        if dob and (dob >= today or admission and dob > admission):
            raise serializers.ValidationError({"date_of_birth": "Enter a past birth date on or before admission."})
        if admission and admission > today:
            raise serializers.ValidationError({"admission_date": "Admission date cannot be in the future."})
        return attrs

    def save_profile(self, values, student=None):
        guardians = values.pop("guardians", None)
        if student:
            for field, value in values.items():
                setattr(student, field, value)
        else:
            student = Student(centre=self.context["centre"], **values)
        phone = guardians[0]["phone"] if guardians is not None else student.guardians.all()[0].phone
        name = " ".join(unicodedata.normalize("NFKC", student.full_name).casefold().split())
        digits = phone.lstrip("+")
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        student.admission_fingerprint = hashlib.sha256(
            f"{name}|{student.date_of_birth}|{digits}".encode(),
        ).hexdigest()
        try:
            with transaction.atomic():
                student.save()
                if guardians is not None:
                    student.guardians.all().delete()
                    Guardian.objects.bulk_create([
                        Guardian(student=student, position=position, **record)
                        for position, record in enumerate(guardians)
                    ])
        except IntegrityError as error:
            if duplicate_constraint(error) == "unique_student_admission":
                raise serializers.ValidationError("A student with this name, birth date and primary phone is already registered.") from error
            raise
        return student

    def create(self, validated_data):
        return self.save_profile(validated_data)

    def update(self, instance, validated_data):
        return self.save_profile(validated_data, instance)


class RosterSerializer(serializers.ModelSerializer):
    batch_name = serializers.CharField(source="batch.name")
    board_name = serializers.CharField(source="board.name")
    primary_phone = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = ["id", "code", "full_name", "standard", "board_name", "batch_name", "status", "archived_at", "primary_phone"]

    def get_primary_phone(self, student):
        guardians = student.guardians.all()
        return guardians[0].phone if guardians else ""


class BillingProfileSerializer(RosterSerializer):
    admission_date = serializers.DateField()
    medium_name = serializers.CharField(source="medium.name")

    class Meta(RosterSerializer.Meta):
        fields = RosterSerializer.Meta.fields + ["admission_date", "medium_name"]
