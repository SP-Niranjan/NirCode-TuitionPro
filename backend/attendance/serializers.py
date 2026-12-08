from django.utils import timezone
from rest_framework import serializers

from students.models import STANDARDS
from .models import Record


class Day(serializers.Serializer):
    batch = serializers.IntegerField(min_value=1)
    date = serializers.DateField()
    standard = serializers.ChoiceField(choices=STANDARDS, required=False)

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Attendance cannot be marked in the future.")
        return value


class Mark(serializers.Serializer):
    student = serializers.UUIDField()
    status = serializers.ChoiceField(choices=Record.Status)
    remarks = serializers.CharField(max_length=500, allow_blank=True, default="")


class Marking(Day):
    session = serializers.IntegerField(min_value=1, required=False)
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    all_present = serializers.BooleanField(default=False)
    marks = Mark(many=True, max_length=500, required=False)

    def validate(self, data):
        marks = data.get("marks", [])
        if data["all_present"] == bool(marks):
            raise serializers.ValidationError("Send individual marks or mark all present.")
        if len({row["student"] for row in marks}) != len(marks):
            raise serializers.ValidationError("A student appears more than once.")
        start, end = data.get("start_time"), data.get("end_time")
        if (start is None) != (end is None) or start and (end <= start or data.get("session")):
            raise serializers.ValidationError("Enter ordered times for a new session only.")
        return data


class CorrectionInput(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    status = serializers.ChoiceField(choices=Record.Status)
    remarks = serializers.CharField(max_length=500, allow_blank=True, default="")
    reason = serializers.CharField(max_length=240)


class Filters(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    batch = serializers.IntegerField(min_value=1, required=False)
    standard = serializers.ChoiceField(choices=STANDARDS, required=False)
    status = serializers.ChoiceField(choices=Record.Status, required=False)
    q = serializers.CharField(max_length=160, allow_blank=True, required=False)
    group = serializers.ChoiceField(choices=["day", "month", "batch", "standard", "student"], required=False)

    def validate(self, data):
        if "date_from" in data and "date_to" in data and data["date_from"] > data["date_to"]:
            raise serializers.ValidationError("End date must not precede start date.")
        return data
