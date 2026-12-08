import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models

from students.models import AcademicOption, Batch, Student
from workspace.models import Centre

ZERO = Decimal("0.00")


class FeeRule(models.Model):
    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=[("monthly", "Monthly"), ("one_time", "One-time")])
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    starts_on = models.DateField()
    ends_before = models.DateField(null=True, blank=True)
    due_day = models.PositiveSmallIntegerField(default=10)
    standard_from = models.PositiveSmallIntegerField(null=True, blank=True)
    standard_to = models.PositiveSmallIntegerField(null=True, blank=True)
    board = models.ForeignKey(AcademicOption, null=True, blank=True, related_name="+", on_delete=models.PROTECT)
    medium = models.ForeignKey(AcademicOption, null=True, blank=True, related_name="+", on_delete=models.PROTECT)
    batch = models.ForeignKey(Batch, null=True, blank=True, on_delete=models.PROTECT)
    student = models.ForeignKey(Student, null=True, blank=True, on_delete=models.PROTECT)
    academic_year = models.CharField(max_length=9, blank=True)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [models.Index(fields=["centre", "enabled", "starts_on"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="fee_rule_nonnegative"),
            models.CheckConstraint(condition=models.Q(due_day__range=(1, 31)), name="fee_rule_due_day_range"),
            models.CheckConstraint(condition=models.Q(kind__in=["monthly", "one_time"]), name="fee_rule_valid_kind"),
            models.CheckConstraint(condition=models.Q(ends_before__isnull=True) | models.Q(ends_before__gt=models.F("starts_on")), name="fee_rule_valid_dates"),
            models.CheckConstraint(
                condition=(models.Q(standard_from__isnull=True, standard_to__isnull=True)
                           | models.Q(standard_from__range=(0, 13), standard_to__range=(0, 13),
                                      standard_from__lte=models.F("standard_to"),
                                      standard_from__isnull=False, standard_to__isnull=False)),
                name="fee_rule_valid_standards",
            ),
        ]


class FeeRevision(models.Model):
    rule = models.ForeignKey(FeeRule, on_delete=models.PROTECT, related_name="revisions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class MonthlyBill(models.Model):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="bills")
    period = models.DateField()
    due_on = models.DateField()
    academic_year = models.CharField(max_length=9)
    base_total = models.DecimalField(max_digits=16, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["period", "id"]
        constraints = [
            models.UniqueConstraint(fields=["student", "period"], name="unique_student_billing_period"),
            models.CheckConstraint(condition=models.Q(base_total__gte=0), name="bill_nonnegative_base"),
        ]


class BillCharge(models.Model):
    bill = models.ForeignKey(MonthlyBill, on_delete=models.PROTECT, related_name="charges")
    rule = models.ForeignKey(FeeRule, on_delete=models.PROTECT)
    description = models.CharField(max_length=100)
    kind = models.CharField(max_length=10)
    amount = models.DecimalField(max_digits=12, decimal_places=2)


class FeeAdjustment(models.Model):
    bill = models.ForeignKey(MonthlyBill, on_delete=models.PROTECT, related_name="adjustments")
    kind = models.CharField(max_length=12, choices=[("charge", "Charge"), ("discount", "Discount"), ("concession", "Concession")])
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=240)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="fee_adjustment_positive"),
            models.CheckConstraint(condition=models.Q(kind__in=["charge", "discount", "concession"]), name="fee_adjustment_valid_kind"),
        ]


class BillingRun(models.Model):
    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    period = models.DateField()
    academic_year = models.CharField(max_length=9)
    due_day = models.PositiveSmallIntegerField(null=True)
    created = models.PositiveIntegerField()
    existing = models.PositiveIntegerField()
    unpriced = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


def payment_reference():
    return "PAY-" + uuid.uuid4().hex.upper()


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        UPI = "upi", "UPI"
        BANK = "bank", "Bank transfer"
        CHEQUE = "cheque", "Cheque"

    centre = models.ForeignKey(Centre, on_delete=models.PROTECT)
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="payments")
    request_id = models.UUIDField()
    receipt = models.CharField(max_length=36, default=payment_reference, unique=True, editable=False)
    paid_on = models.DateField()
    billing_period = models.DateField(null=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=6, choices=Method)
    external_ref = models.CharField(max_length=120, blank=True)
    remarks = models.CharField(max_length=240, blank=True)
    outstanding_after = models.DecimalField(max_digits=18, decimal_places=2, default=ZERO)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    reversed_at = models.DateTimeField(null=True)
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    reversal_reason = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["-paid_on", "-id"]
        indexes = [
            models.Index(fields=["centre", "paid_on"], name="billing_centre_paid_on_idx"),
            models.Index(fields=["centre", "reversed_at"], condition=models.Q(reversed_at__isnull=False), name="billing_centre_reversed_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["centre", "request_id"], name="unique_payment_request"),
            models.UniqueConstraint(fields=["centre", "method", "external_ref"], condition=~models.Q(external_ref=""), name="unique_payment_external_reference"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_positive_amount"),
            models.CheckConstraint(condition=models.Q(method__in=["cash", "upi", "bank", "cheque"]), name="payment_valid_method"),
        ]


class PaymentAllocation(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="allocations")
    bill = models.ForeignKey(MonthlyBill, on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_allocation_positive"),
        ]
