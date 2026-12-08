import json
import re

from django.db import IntegrityError, transaction
from django.db.models import OuterRef, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from students.exports import export_table
from students.models import AcademicOption, Batch, Guardian, STANDARDS, Student
from students.serializers import AcademicOptionSerializer, BatchSerializer, duplicate_constraint
from students.views import CentreStudentsView
from workspace.models import Centre, Membership

from .models import ZERO, BillingRun, FeeRevision, FeeRule, MonthlyBill, Payment
from .serializers import (
    AdjustmentInput, AdjustmentSerializer, BillSerializer, FeeRuleSerializer, GenerateSerializer,
    PaymentInput, PaymentSerializer, PendingFilters, RevisionSerializer, RunSerializer,
)
from .services import (
    adjust_bill, audit, bill_balances, current_outstanding, generate_bills, payment_credit,
    record_payment, reverse_payment, student_lock, sum_by,
)


class BillingView(CentreStudentsView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not self.manager and self.role != Membership.Role.ACCOUNTANT:
            raise PermissionDenied()

    def student_lookup(self, student_id):
        return get_object_or_404(Student, pk=student_id, centre=self.centre)


class BillingSetupView(BillingView):
    def get(self, request, centre_id):
        options = AcademicOption.objects.filter(centre=self.centre).order_by("name")
        batches = Batch.objects.filter(centre=self.centre).select_related("teacher__user").order_by("name")
        return Response({"options": AcademicOptionSerializer(options, many=True).data,
                         "batches": BatchSerializer(batches, many=True).data,
                         "standards": [value for value, _ in STANDARDS], "payment_methods": self.centre.payment_methods})


class FeeRulesView(BillingView):
    def get(self, request, centre_id):
        self.require_manager()
        rows = FeeRule.objects.filter(centre=self.centre)
        return Response(FeeRuleSerializer(rows, many=True).data)

    def post(self, request, centre_id):
        return self.save_rule(request)

    @transaction.atomic
    def save_rule(self, request, rule_id=None):
        self.require_manager()
        Centre.objects.select_for_update(no_key=True).get(pk=self.centre.pk)
        rows = FeeRule.objects.filter(centre=self.centre)
        rule = None if rule_id is None else get_object_or_404(rows, pk=rule_id)
        serializer = FeeRuleSerializer(rule, data=request.data, partial=rule is not None,
                                       context={"centre": self.centre})
        serializer.is_valid(raise_exception=True)
        before = FeeRuleSerializer(rule).data if rule else None
        updated = serializer.save(centre=self.centre)
        if before is not None and not updated.revisions.exists():
            FeeRevision.objects.create(rule=updated, actor=None, snapshot=json.loads(JSONRenderer().render(before)))
        FeeRevision.objects.create(rule=updated, actor=request.user, snapshot=json.loads(JSONRenderer().render(serializer.data)))
        audit(self.centre, request.user, "billing.rule.update" if rule else "billing.rule.create")
        return Response(serializer.data, status=200 if rule else 201)


class FeeRuleView(FeeRulesView):
    def get(self, request, centre_id, rule_id):
        self.require_manager()
        rule = get_object_or_404(FeeRule, centre=self.centre, id=rule_id)
        return Response(RevisionSerializer(rule.revisions.order_by("-pk"), many=True).data)

    def post(self, request, centre_id, rule_id):
        return self.http_method_not_allowed(request)

    def patch(self, request, centre_id, rule_id):
        return self.save_rule(request, rule_id)


class BillingRunsView(BillingView):
    def get(self, request, centre_id):
        rows = BillingRun.objects.filter(centre=self.centre).order_by("-pk")[:50]
        return Response(RunSerializer(rows, many=True).data)

    def post(self, request, centre_id):
        serializer = GenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = generate_bills(self.centre, request.user, **serializer.validated_data)
        return Response(RunSerializer(run).data, status=201)


def matching_students(centre, text):
    rows = Student.objects.filter(centre=centre)
    if text:
        text = text.strip()
        lookup = Q(full_name__icontains=text) | Q(code__icontains=text)
        if re.fullmatch(r"[+0-9\s().-]+", text):
            digits = re.sub(r"\D", "", text)
            if digits:
                guardians = Guardian.objects.filter(
                    Q(phone__contains=digits) | Q(alternative_phone__contains=digits), student__centre=centre,
                ).values("student_id")
                lookup |= Q(pk__in=guardians)
        rows = rows.filter(lookup)
    return rows


class StudentLookupView(BillingView):
    def post(self, request, centre_id):
        query = serializers.CharField(max_length=160, allow_blank=True).run_validation(request.data.get("q", ""))
        paginator = PageNumberPagination()
        paginator.page_size = 20
        students = matching_students(self.centre, query).values("id", "full_name", "code", "archived_at")
        page = paginator.paginate_queryset(students, request, view=self)
        return paginator.get_paginated_response(page)


class StudentLedgerView(BillingView):
    def get(self, request, centre_id, student_id):
        student = self.student_lookup(student_id)
        bills = bill_balances(student.bills.all()).prefetch_related("charges", "adjustments")
        payments = payment_credit(student.payments.all()).prefetch_related("allocations__bill")
        month = request.query_params.get("payment_month", "")
        if month:
            parsed = GenerateSerializer(data={"period": month})
            parsed.is_valid(raise_exception=True)
            period = parsed.validated_data["period"]
            payments = payments.filter(paid_on__year=period.year, paid_on__month=period.month)
        invoice_pager = PageNumberPagination()
        invoice_pager.page_size = 20
        invoice_pager.page_query_param = "bills_page"
        payment_pager = PageNumberPagination()
        payment_pager.page_size = 20
        payment_pager.page_query_param = "payments_page"
        bills = invoice_pager.paginate_queryset(bills, request)
        payments = payment_pager.paginate_queryset(payments, request)
        return Response({
            "student": {"id": student.pk, "name": student.full_name, "code": student.code},
            "outstanding": str(current_outstanding(student)),
            "credit": str(payment_credit(student.payments.all()).aggregate(total=Sum("unapplied"))["total"] or ZERO),
            "bills": BillSerializer(bills, many=True).data,
            "payments": PaymentSerializer(payments, many=True).data,
            "bills_paging": {"previous": invoice_pager.page.has_previous(), "next": invoice_pager.page.has_next()},
            "payments_paging": {"previous": payment_pager.page.has_previous(), "next": payment_pager.page.has_next()},
        })


class AdjustBillView(BillingView):
    @transaction.atomic
    def post(self, request, centre_id, student_id, bill_id):
        self.require_manager()
        student = student_lock(self.centre, student_id)
        bill = get_object_or_404(MonthlyBill, student=student, pk=bill_id)
        serializer = AdjustmentInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        adjustment = adjust_bill(bill, serializer.validated_data, request.user)
        return Response(AdjustmentSerializer(adjustment).data, status=201)


class PaymentView(BillingView):
    @transaction.atomic
    def post(self, request, centre_id, student_id):
        student = student_lock(self.centre, student_id)
        serializer = PaymentInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                payment, created = record_payment(self.centre, student, request.user, serializer.validated_data)
        except IntegrityError as error:
            if duplicate_constraint(error) in {"unique_payment_external_reference", "unique_payment_request"}:
                raise ValidationError("This payment reference has already been recorded.") from error
            raise
        return Response(PaymentSerializer(payment).data, status=201 if created else 200)


class ReversePaymentView(BillingView):
    @transaction.atomic
    def post(self, request, centre_id, student_id, payment_id):
        self.require_manager()
        student = student_lock(self.centre, student_id)
        payment = get_object_or_404(Payment, centre=self.centre, student=student, pk=payment_id)
        reason = serializers.CharField(max_length=240).run_validation(request.data.get("reason"))
        payment = reverse_payment(payment, request.user, reason)
        return Response(PaymentSerializer(payment).data)


def pending_query(centre, values):
    students = matching_students(centre, values.get("q", ""))
    if standard := values.get("standard"):
        if standard not in dict(STANDARDS):
            raise ValidationError({"standard": "Select a supported standard."})
        students = students.filter(standard=standard)
    if batch := values.get("batch"):
        students = students.filter(batch_id=batch)
    bills = MonthlyBill.objects.filter(student__in=students)
    if period := values.get("period"):
        bills = bills.filter(period=period)
    if start := values.get("due_after"):
        bills = bills.filter(due_on__gte=start)
    if end := values.get("due_before"):
        bills = bills.filter(due_on__lte=end)
    if values.get("overdue"):
        bills = bills.filter(due_on__lt=timezone.localdate())
    previous = bill_balances(MonthlyBill.objects.filter(student=OuterRef("student_id"), period__lt=OuterRef("period")))
    return bill_balances(bills).filter(outstanding__gt=0).annotate(
        previous_balance=sum_by(previous, "student", "outstanding"),
    ).select_related("student__batch").prefetch_related("student__guardians").order_by("due_on", "student__full_name", "id")


def pending_row(bill):
    student = bill.student
    guardians = student.guardians.all()
    return {"student": str(student.pk), "code": student.code, "name": student.full_name,
            "standard": student.standard, "batch": student.batch.name, "phone": guardians[0].phone if guardians else "",
            "period": bill.period.isoformat(), "due_on": bill.due_on.isoformat(), "outstanding": str(bill.outstanding),
            "previous_balance": str(bill.previous_balance), "overdue": bill.due_on < timezone.localdate()}


class PendingView(BillingView):
    def post(self, request, centre_id, extension=None):
        serializer = PendingFilters(data=request.data)
        serializer.is_valid(raise_exception=True)
        rows = pending_query(self.centre, serializer.validated_data)
        if extension:
            if extension not in ("csv", "xlsx"):
                raise NotFound()
            keys = ["code", "name", "standard", "batch", "phone", "period", "due_on", "outstanding", "previous_balance"]
            labels = ["Student ID", "Name", "Standard", "Batch", "Guardian phone", "Billing month", "Due date",
                      "Bill outstanding", "Earlier balance"]
            data = ([pending_row(bill)[key] for key in keys] for bill in rows.iterator(chunk_size=500))
            response = export_table(labels, data, extension, "pending-fees")
            audit(self.centre, request.user, f"billing.pending.export.{extension}")
            return response
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(rows, request, view=self)
        response = paginator.get_paginated_response([pending_row(row) for row in page])
        response.data["total_outstanding"] = str(rows.aggregate(total=Sum("outstanding"))["total"] or ZERO)
        return response
