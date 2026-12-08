import re
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from students.models import AcademicOption, Batch, Student

from .models import BillCharge, BillingRun, FeeAdjustment, FeeRevision, FeeRule, MonthlyBill, Payment, PaymentAllocation


def validate_period(value):
    if value is not None and (value.day != 1 or not 2000 <= value.year <= 9998):
        raise serializers.ValidationError("Use the first day of a month from 2000 onward.")
    return value


def validate_year(value):
    if not value:
        return value
    if not re.fullmatch("[0-9]{4}-[0-9]{4}", value) or int(value[5:]) != int(value[:4]) + 1:
        raise serializers.ValidationError("Use two consecutive years, such as 2026-2027.")
    return value


class FeeRuleSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.00"))
    standard_from = serializers.IntegerField(min_value=0, max_value=13, required=False, allow_null=True)
    standard_to = serializers.IntegerField(min_value=0, max_value=13, required=False, allow_null=True)
    due_day = serializers.IntegerField(min_value=1, max_value=31, required=False)

    class Meta:
        model = FeeRule
        fields = ["id", "name", "kind", "amount", "starts_on", "ends_before", "due_day", "standard_from",
                  "standard_to", "board", "medium", "batch", "student", "academic_year", "enabled"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if centre := self.context.get("centre"):
            for field in ("board", "medium"):
                self.fields[field].queryset = AcademicOption.objects.filter(centre=centre, kind=field)
            self.fields["batch"].queryset = Batch.objects.filter(centre=centre)
            self.fields["student"].queryset = Student.objects.filter(centre=centre, archived_at__isnull=True)

    validate_starts_on = staticmethod(validate_period)
    validate_ends_before = staticmethod(validate_period)
    validate_academic_year = staticmethod(validate_year)

    def validate(self, attrs):
        def value(key):
            return attrs.get(key, getattr(self.instance, key, None))

        start, end = value("starts_on"), value("ends_before")
        first, last = value("standard_from"), value("standard_to")
        if end and start >= end:
            raise serializers.ValidationError({"ends_before": "The end month must follow the start month."})
        if (first is None) != (last is None) or first is not None and first > last:
            raise serializers.ValidationError({"standard_to": "Choose an ordered start and end standard, or leave both blank."})
        return attrs


class RevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeRevision
        fields = ["id", "snapshot", "created_at"]


class GenerateSerializer(serializers.Serializer):
    period = serializers.DateField()
    due_day = serializers.IntegerField(min_value=1, max_value=31, required=False, allow_null=True)
    academic_year = serializers.CharField(required=False, allow_blank=True, max_length=9)

    validate_period = staticmethod(validate_period)
    validate_academic_year = staticmethod(validate_year)


class RunSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingRun
        fields = ["id", "period", "academic_year", "due_day", "created", "existing", "unpriced", "created_at"]


class AdjustmentInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=FeeAdjustment._meta.get_field("kind").choices)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    reason = serializers.CharField(max_length=240)


class PaymentInput(serializers.Serializer):
    request_id = serializers.UUIDField()
    paid_on = serializers.DateField()
    billing_period = serializers.DateField(required=False, allow_null=True, default=None)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    external_ref = serializers.CharField(max_length=120, allow_blank=True, default="")
    remarks = serializers.CharField(max_length=240, allow_blank=True, default="")

    validate_billing_period = staticmethod(validate_period)

    def validate_external_ref(self, value):
        return value.upper()

    def validate_paid_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Payment date cannot be in the future.")
        return value


class AdjustmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeAdjustment
        fields = ["id", "kind", "amount", "reason", "created_at"]


class ChargeSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillCharge
        fields = ["description", "kind", "amount"]


class BillSerializer(serializers.ModelSerializer):
    charges = ChargeSerializer(many=True)
    adjustments = AdjustmentSerializer(many=True)
    paid = serializers.DecimalField(max_digits=18, decimal_places=2)
    outstanding = serializers.DecimalField(max_digits=18, decimal_places=2)
    total = serializers.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        model = MonthlyBill
        fields = ["id", "period", "due_on", "academic_year", "base_total", "total", "paid",
                  "outstanding", "charges", "adjustments"]


class AllocationSerializer(serializers.ModelSerializer):
    period = serializers.DateField(source="bill.period")

    class Meta:
        model = PaymentAllocation
        fields = ["period", "amount"]


class PaymentSerializer(serializers.ModelSerializer):
    allocations = AllocationSerializer(many=True)
    unapplied = serializers.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        model = Payment
        fields = ["id", "receipt", "paid_on", "billing_period", "amount", "unapplied", "outstanding_after",
                  "method", "external_ref", "remarks", "reversed_at", "reversal_reason", "allocations"]


class PendingFilters(serializers.Serializer):
    period = serializers.DateField(required=False)
    due_after = serializers.DateField(required=False)
    due_before = serializers.DateField(required=False)
    standard = serializers.CharField(max_length=3, required=False)
    batch = serializers.IntegerField(min_value=1, required=False)
    q = serializers.CharField(max_length=160, allow_blank=True, required=False)
    overdue = serializers.BooleanField(required=False, default=False)

    validate_period = staticmethod(validate_period)

    def validate(self, attrs):
        if attrs.get("due_after") and attrs.get("due_before") and attrs["due_after"] > attrs["due_before"]:
            raise serializers.ValidationError({"due_before": "End date cannot be before the start date."})
        return attrs
