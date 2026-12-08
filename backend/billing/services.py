from calendar import monthrange
from decimal import Decimal

from django.db import transaction
from django.db.models import Case, DecimalField, F, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from students.models import STANDARDS, Student
from workspace.models import AuditEvent, Centre

from .models import (
    ZERO, BillCharge, BillingRun, FeeAdjustment, FeeRule, MonthlyBill, Payment, PaymentAllocation,
)

RANK = {standard: rank for rank, (standard, _) in enumerate(STANDARDS)}
MONEY = DecimalField(max_digits=18, decimal_places=2)


def audit(centre, actor, action):
    AuditEvent.objects.create(centre=centre, actor=actor, action=action)


def sum_by(query, group_field, expression):
    grouped = query.order_by().values(group_field).annotate(total=Sum(expression)).values("total")
    return Coalesce(Subquery(grouped, output_field=MONEY), Value(ZERO, output_field=MONEY))


def bill_balances(query):
    adjustments = FeeAdjustment.objects.filter(bill=OuterRef("pk"))
    active = PaymentAllocation.objects.filter(bill=OuterRef("pk"), payment__reversed_at__isnull=True)
    signed = Case(When(kind="charge", then=F("amount")), default=-F("amount"), output_field=MONEY)
    return query.annotate(adjustment_total=sum_by(adjustments, "bill", signed),
                          paid=sum_by(active, "bill", "amount")).annotate(
        total=F("base_total") + F("adjustment_total"),
        outstanding=F("base_total") + F("adjustment_total") - F("paid"),
    )


def payment_credit(query):
    allocations = PaymentAllocation.objects.filter(payment=OuterRef("pk"))
    return query.annotate(allocated=sum_by(allocations, "payment", "amount")).annotate(
        unapplied=Case(When(reversed_at__isnull=False, then=Value(ZERO)),
                       default=F("amount") - F("allocated"), output_field=MONEY),
    )


def student_lock(centre, student_id):
    return get_object_or_404(Student.objects.select_for_update(no_key=True), centre=centre, pk=student_id)


def apply_credit(student):
    bills = list(bill_balances(MonthlyBill.objects.filter(student=student)).filter(outstanding__gt=0))
    if not bills:
        return
    credits = payment_credit(student.payments.filter(reversed_at__isnull=True)).filter(
        unapplied__gt=0,
    ).order_by("paid_on", "id")
    allocations = []
    for payment in credits:
        credit = payment.unapplied
        ordered_bills = sorted(bills, key=lambda bill: bill.period != payment.billing_period)
        for bill in ordered_bills:
            if credit <= ZERO:
                break
            if bill.outstanding <= ZERO:
                continue
            amount = min(bill.outstanding, credit)
            allocations.append(PaymentAllocation(bill=bill, payment=payment, amount=amount))
            bill.outstanding -= amount
            credit -= amount
    PaymentAllocation.objects.bulk_create(allocations)


def school_year(period):
    first = period.year if period.month >= 6 else period.year - 1
    return f"{first:04d}-{first + 1:04d}"


def rule_priority(rule):
    rank = (
        bool(rule.student_id), bool(rule.batch_id), bool(rule.board_id), bool(rule.medium_id),
        bool(rule.academic_year), rule.standard_from is not None,
        -(rule.standard_to - rule.standard_from) if rule.standard_from is not None else 0,
        rule.starts_on, rule.pk,
    )
    return rank


def matching_rules(rules, student, period):
    standard = RANK[student.standard]
    selected = {}
    for rule in rules:
        if any(value is not None and value != target for value, target in [
            (rule.student_id, student.pk), (rule.batch_id, student.batch_id),
            (rule.board_id, student.board_id), (rule.medium_id, student.medium_id),
        ]):
            continue
        if rule.standard_from is not None and not rule.standard_from <= standard <= rule.standard_to:
            continue
        if rule.kind == "one_time" and rule.starts_on != period:
            continue
        key = "monthly" if rule.kind == "monthly" else "one_time:" + rule.name.casefold()
        selected.setdefault(key, rule)
    return list(selected.values())


@transaction.atomic
def generate_bills(centre, actor, period, academic_year="", due_day=None):
    centre = Centre.objects.select_for_update(no_key=True).get(pk=centre.pk)
    academic_year = academic_year or centre.academic_year or school_year(period)
    rules = sorted(FeeRule.objects.filter(
        centre=centre, enabled=True, starts_on__lte=period,
    ).filter(Q(ends_before=None) | Q(ends_before__gt=period)).filter(
        Q(academic_year="") | Q(academic_year=academic_year),
    ), key=rule_priority, reverse=True)
    last_day = monthrange(period.year, period.month)[1]
    students = Student.objects.select_for_update(no_key=True).filter(
        centre=centre, archived_at__isnull=True, status=Student.Status.ACTIVE,
        admission_date__lte=period.replace(day=last_day),
    ).order_by("pk")
    existing_ids = set(MonthlyBill.objects.filter(student__centre=centre, period=period).values_list("student_id", flat=True))
    totals = {"created": 0, "existing": 0, "unpriced": 0}
    for student in students:
        if student.pk in existing_ids:
            totals["existing"] += 1
            continue
        selected = matching_rules(rules, student, period)
        if not selected:
            totals["unpriced"] += 1
            continue
        primary = next((rule for rule in selected if rule.kind == "monthly"), selected[0])
        bill = MonthlyBill.objects.create(
            student=student, period=period, academic_year=academic_year,
            due_on=period.replace(day=min(due_day or primary.due_day, last_day)),
            base_total=sum((rule.amount for rule in selected), ZERO),
        )
        BillCharge.objects.bulk_create([
            BillCharge(bill=bill, rule=rule, description=rule.name, amount=rule.amount, kind=rule.kind)
            for rule in selected
        ])
        apply_credit(student)
        totals["created"] += 1
    run = BillingRun.objects.create(
        centre=centre, actor=actor, period=period, academic_year=academic_year, due_day=due_day, **totals,
    )
    audit(centre, actor, "billing.generate")
    return run


def payment_snapshot(payment):
    return payment_credit(Payment.objects.all()).prefetch_related("allocations__bill").get(pk=payment.pk)


def adjust_bill(bill, values, actor):
    balance = bill_balances(MonthlyBill.objects.all()).get(pk=bill.pk).outstanding
    if values["kind"] != "charge" and values["amount"] > balance:
        raise ValidationError({"amount": "A discount or concession cannot exceed the unpaid bill balance."})
    adjustment = FeeAdjustment.objects.create(bill=bill, actor=actor, **values)
    if adjustment.kind == "charge":
        apply_credit(bill.student)
    audit(bill.student.centre, actor, f"billing.adjustment.{adjustment.kind}")
    return adjustment


def current_outstanding(student):
    return bill_balances(student.bills.all()).aggregate(total=Sum("outstanding"))["total"] or ZERO


def record_payment(centre, student, actor, values):
    existing = Payment.objects.filter(centre=centre, request_id=values["request_id"]).first()
    if existing:
        if existing.student_id != student.pk or any(getattr(existing, field) != value for field, value in values.items()):
            raise ValidationError("This payment retry does not match the original payment.")
        return payment_snapshot(existing), False
    if values["method"] not in centre.payment_methods:
        raise ValidationError({"method": "This payment method is disabled for the centre."})
    if student.archived_at and current_outstanding(student) < values["amount"]:
        raise ValidationError("An archived student may settle outstanding bills only.")
    payment = Payment.objects.create(centre=centre, student=student, recorded_by=actor, **values)
    apply_credit(student)
    payment.outstanding_after = current_outstanding(student)
    payment.save(update_fields=["outstanding_after"])
    audit(centre, actor, "billing.payment.record")
    return payment_snapshot(payment), True


def reverse_payment(payment, actor, reason):
    if not payment.reversed_at:
        payment.reversed_at = timezone.now()
        payment.reversed_by = actor
        payment.reversal_reason = reason
        payment.save(update_fields=["reversed_at", "reversed_by", "reversal_reason"])
        apply_credit(payment.student)
        audit(payment.centre, actor, "billing.payment.reverse")
    return payment_snapshot(payment)
