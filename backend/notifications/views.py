from collections import defaultdict
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, F, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from attendance.models import Record
from attendance.services import counts, percentage
from billing.models import MonthlyBill, Payment, ZERO
from billing.services import bill_balances, sum_by
from students.models import Batch, Guardian, STANDARDS
from students.serializers import duplicate_constraint
from students.views import CentreStudentsView
from workspace.models import AuditEvent, Membership

from .models import Kind, Notice, Template
from .services import (
    ATTENDANCE, CATEGORIES, FEE, VARIABLES, allowed_students, candidates, context_for,
    phone_number, render, student_for, validate_template, whatsapp_url, window,
)


class DateFilters(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    q = serializers.CharField(max_length=160, allow_blank=True, required=False)

    def validate(self, data):
        if "date_from" in data and "date_to" in data and data["date_from"] > data["date_to"]:
            raise ValidationError("End date must not precede start date.")
        return data


class CandidateFilters(DateFilters):
    kind = serializers.ChoiceField(choices=Kind)
    period = serializers.DateField(required=False)
    batch = serializers.IntegerField(min_value=1, required=False)
    standard = serializers.ChoiceField(choices=STANDARDS, required=False)

    def validate_period(self, value):
        if value.day != 1:
            raise ValidationError("Use the first day of the billing month.")
        return value


class Selection(serializers.Serializer):
    source = serializers.CharField(max_length=36)
    guardian = serializers.IntegerField(min_value=1, required=False)


class Preparation(CandidateFilters):
    template = serializers.IntegerField(min_value=1)
    items = Selection(many=True, allow_empty=False, max_length=50)


class HistoryFilters(DateFilters):
    student = serializers.UUIDField(required=False)
    kind = serializers.ChoiceField(choices=Kind, required=False)
    status = serializers.ChoiceField(choices=Notice.Status, required=False)


class TemplateForm(serializers.ModelSerializer):
    class Meta:
        model = Template
        fields = ["id", "name", "category", "language", "body", "active"]

    def validate(self, data):
        category = data.get("category", getattr(self.instance, "category", None))
        body = data.get("body", getattr(self.instance, "body", ""))
        if self.instance and category != self.instance.category:
            raise ValidationError({"category": "Create a new template to change its category."})
        validate_template(category, body)
        return data


def history_row(row):
    return {"id": row.pk, "student": row.student_id, "student_name": row.student.full_name,
            "student_code": row.student.code, "guardian_name": row.guardian_name, "kind": row.kind,
            "template": row.template.name, "status": row.status, "prepared_at": row.prepared_at,
            "prepared_by": row.prepared_by.get_username() if row.prepared_by else None,
            "initiated_by": row.initiated_by.get_username() if row.initiated_by else None,
            "opened_at": row.opened_at, "sent_at": row.sent_at, "delivered_at": row.delivered_at}


def preview(row):
    return {**history_row(row), "phone": "+" + row.phone, "message": row.message}


class ScopedNotices(CentreStudentsView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if self.manager:
            self.kinds = set(Kind.values)
        elif self.role == Membership.Role.TEACHER:
            self.kinds = ATTENDANCE
        elif self.role == Membership.Role.ACCOUNTANT:
            self.kinds = FEE | {Kind.PAYMENT}
        else:
            raise PermissionDenied()

    def require_kind(self, kind):
        if kind not in self.kinds:
            raise PermissionDenied()

    def scoped_students(self):
        return allowed_students(self.centre, self.request.user, self.role)

    def notices(self):
        rows = Notice.objects.filter(centre=self.centre, student__centre=self.centre, kind__in=self.kinds)
        if self.role == Membership.Role.TEACHER:
            rows = rows.filter(student__in=self.scoped_students(), attendance_batch_id=F("student__batch_id"))
        return rows.select_related("student", "template", "prepared_by", "initiated_by")

    def page(self, rows, represent):
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(rows, self.request, view=self)
        return paginator.get_paginated_response([represent(row) for row in page])

    def audit_notice(self, action):
        AuditEvent.objects.create(centre=self.centre, actor=self.request.user, action="notification." + action)


class Setup(ScopedNotices):
    def get(self, request, centre_id):
        categories = {CATEGORIES[kind] for kind in self.kinds}
        templates = Template.objects.filter(centre=self.centre, category__in=categories)
        if not self.manager:
            templates = templates.filter(active=True)
        batch_ids = self.scoped_students().order_by().values("batch_id")
        totals = {item["status"]: item["total"] for item in self.notices().order_by().values("status").annotate(total=Count("pk"))}
        return Response({"kinds": [{"id": key, "name": label, "category": CATEGORIES[key]}
                                   for key, label in Kind.choices if key in self.kinds],
                         "templates": TemplateForm(templates, many=True).data,
                         "variables": {key: sorted(VARIABLES[key]) for key in sorted(categories)},
                         "batches": list(Batch.objects.filter(centre=self.centre, pk__in=batch_ids).order_by("name").values("id", "name")),
                         "standards": [key for key, _ in STANDARDS],
                         "totals": {key: totals.get(key, 0) for key in Notice.Status.values}})


class Templates(ScopedNotices):
    @transaction.atomic
    def save(self, request, template_id=None):
        self.require_manager()
        instance = None
        if template_id is not None:
            instance = get_object_or_404(Template.objects.select_for_update(), centre=self.centre, pk=template_id)
        form = TemplateForm(instance, data=request.data, partial=instance is not None)
        form.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                form.save(centre=self.centre)
        except IntegrityError as error:
            if duplicate_constraint(error) == "notification_template_name":
                raise ValidationError({"name": "A template with this name already exists."}) from error
            raise
        self.audit_notice("template.save")
        return Response(form.data, status=200 if instance else 201)

    def post(self, request, centre_id):
        return self.save(request)

    def patch(self, request, centre_id, template_id):
        return self.save(request, template_id)


class Candidates(ScopedNotices):
    def post(self, request, centre_id):
        form = CandidateFilters(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        kind = data["kind"]
        self.require_kind(kind)
        rows = candidates(kind, self.scoped_students(), data)

        def represent(row):
            student = student_for(kind, row)
            result = {"source": str(row.pk), "student": student.pk, "name": student.full_name,
                      "code": student.code, "standard": student.standard}
            if kind in FEE:
                result.update(amount=str(row.outstanding), date=row.due_on, period=row.period)
            if kind == Kind.PAYMENT:
                result.update(amount=str(row.amount), date=row.paid_on)
            if kind in (Kind.ABSENT, Kind.LATE):
                result.update(date=row.session.date)
            return result

        return self.page(rows, represent)


class Guardians(ScopedNotices):
    def get(self, request, centre_id, student_id, kind):
        self.require_kind(kind)
        student = get_object_or_404(self.scoped_students(), pk=student_id)
        result = []
        for guardian in student.guardians.all():
            try:
                number = "+" + phone_number(guardian.phone)
            except ValidationError:
                number = None
            result.append({"id": guardian.pk, "name": guardian.name, "relationship": guardian.relationship, "phone": number})
        return Response(result)


def source_id(kind, value):
    try:
        if kind in (Kind.SUMMARY, Kind.ANNOUNCEMENT):
            return UUID(value)
        if not value.isascii() or not value.isdecimal() or not 0 < int(value) <= 2**63 - 1:
            raise ValueError
        return int(value)
    except ValueError as error:
        raise ValidationError("Invalid reminder source.") from error


class Prepare(ScopedNotices):
    @transaction.atomic
    def post(self, request, centre_id):
        form = Preparation(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        kind = data["kind"]
        self.require_kind(kind)
        template = get_object_or_404(Template, centre=self.centre, pk=data["template"], active=True,
                                     category=CATEGORIES[kind])
        ids = [source_id(kind, item["source"]) for item in data["items"]]
        if len(set(ids)) != len(ids):
            raise ValidationError("A reminder source appears more than once.")
        rows = candidates(kind, self.scoped_students(), data)
        found = {row.pk: row for row in rows.filter(pk__in=ids)}
        student_ids = {student_for(kind, row).pk for row in found.values()}
        # The same student lock is used by admissions and billing writes.
        locked = set(self.scoped_students().filter(pk__in=student_ids).order_by("pk")
                     .select_for_update(of=("self",), no_key=True).values_list("pk", flat=True))
        if kind in FEE:
            earlier = bill_balances(MonthlyBill.objects.filter(student=OuterRef("student_id"), period__lt=OuterRef("period")))
            rows = rows.annotate(previous_for_reminder=sum_by(earlier, "student", "outstanding"))
        found = {row.pk: row for row in rows.filter(pk__in=ids)}
        guardians = defaultdict(list)
        for guardian in Guardian.objects.filter(student_id__in=locked):
            guardians[guardian.student_id].append(guardian)
        attendance_totals = {}
        if kind == Kind.SUMMARY:
            start, end = window(kind, data)
            metrics = Record.objects.filter(student_id__in=locked, session__batch_id=F("student__batch_id"),
                                            session__date__range=(start, end))
            attendance_totals = {
                item["student_id"]: percentage({key: item[key] for key in counts()})
                for item in metrics.order_by().values("student_id").annotate(**counts())
            }
        choices, skipped = [], []
        for pk, item in zip(ids, data["items"]):
            row = found.get(pk)
            if row is None or student_for(kind, row).pk not in locked:
                skipped.append({"source": str(pk), "reason": "Source is no longer eligible."})
                continue
            student = student_for(kind, row)
            options = guardians[student.pk]
            if requested := item.get("guardian"):
                options = [guardian for guardian in options if guardian.pk == requested]
            guardian = next(iter(options), None)
            try:
                phone = phone_number(guardian.phone if guardian else "")
                context, source, batch, facts = context_for(
                    kind, row, guardian, self.centre, data, template.language, attendance_totals.get(student.pk),
                )
                body = render(template, context)
            except ValidationError as error:
                skipped.append({"source": str(pk), "reason": " ".join(str(value) for value in error.detail)
                                if isinstance(error.detail, list) else "The template cannot be rendered."})
                continue
            choices.append(Notice(centre=self.centre, student=student, template=template, attendance_batch_id=batch,
                                  kind=kind, source=source, facts=facts, guardian_id_snapshot=guardian.pk,
                                  guardian_name=guardian.name, phone=phone, message=body, prepared_by=request.user))

        matching = defaultdict(list)
        if choices:
            pairs = Q()
            for choice in choices:
                pairs |= Q(student_id=choice.student_id, source=choice.source, phone=choice.phone)
            for notice in self.notices().filter(pairs, kind=kind):
                matching[notice.student_id, notice.source, notice.phone].append(notice)
        prepared, created = [], []
        for choice in choices:
            history = matching[choice.student_id, choice.source, choice.phone]
            reused = next((notice for notice in history if notice.status == Notice.Status.PREPARED
                           and notice.message == choice.message and notice.template_id == template.pk
                           and notice.guardian_id_snapshot == choice.guardian_id_snapshot
                           and notice.facts == choice.facts), None)
            prepared.append((reused or choice, bool(history)))
            if reused is None:
                created.append(choice)
        if created:
            Notice.objects.bulk_create(created)
            AuditEvent.objects.bulk_create([AuditEvent(centre=self.centre, actor=request.user, action="notification.prepare")
                                           for _ in created])
        prepared = [{**preview(row), "duplicate": duplicate} for row, duplicate in prepared]
        return Response({"prepared": prepared, "skipped": skipped})


class History(ScopedNotices):
    def post(self, request, centre_id):
        form = HistoryFilters(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        rows = self.notices()
        if kind := data.get("kind"):
            self.require_kind(kind)
            rows = rows.filter(kind=kind)
        for key, lookup in (("student", "student_id"), ("status", "status"),
                            ("date_from", "prepared_at__date__gte"), ("date_to", "prepared_at__date__lte")):
            if key in data:
                rows = rows.filter(**{lookup: data[key]})
        if q := data.get("q"):
            rows = rows.filter(Q(student__full_name__icontains=q) | Q(student__code__icontains=q)
                               | Q(guardian_name__icontains=q))
        return self.page(rows, history_row)


class Detail(ScopedNotices):
    def get(self, request, centre_id, notice_id):
        row = get_object_or_404(self.notices(), pk=notice_id)
        duplicate = self.notices().filter(student=row.student, kind=row.kind, source=row.source, phone=row.phone).exclude(pk=row.pk).exists()
        return Response({**preview(row), "duplicate": duplicate})


class Review(serializers.Serializer):
    reviewed = serializers.BooleanField()


class OpenWhatsApp(ScopedNotices):
    @transaction.atomic
    def post(self, request, centre_id, notice_id):
        form = Review(data=request.data)
        form.is_valid(raise_exception=True)
        if not form.validated_data["reviewed"]:
            raise ValidationError("Review the recipient and message before opening WhatsApp.")
        notice = get_object_or_404(self.notices().select_for_update(of=("self",)), pk=notice_id)
        if notice.status in (Notice.Status.SENT, Notice.Status.DELIVERED):
            raise ValidationError("This reminder has already been reported as sent.")
        guardian = Guardian.objects.filter(pk=notice.guardian_id_snapshot, student=notice.student,
                                            student__archived_at__isnull=True).first()
        if not guardian or guardian.name != notice.guardian_name or phone_number(guardian.phone) != notice.phone:
            raise ValidationError("The guardian record changed. Prepare a fresh reminder.")
        if notice.kind in FEE:
            bills = bill_balances(MonthlyBill.objects.filter(student=notice.student))
            bill = bills.filter(pk=notice.source, outstanding__gt=0).first()
            if bill is None:
                raise ValidationError("This bill no longer has an outstanding balance.")
            earlier = sum(bills.filter(period__lt=bill.period).values_list("outstanding", flat=True), ZERO)
            if notice.facts != {"balance": str(bill.outstanding), "due_date": bill.due_on.isoformat(), "earlier": str(earlier)}:
                raise ValidationError("The bill balance or due date changed. Prepare a fresh reminder.")
        if notice.kind == Kind.PAYMENT and not Payment.objects.filter(
            student=notice.student, pk=notice.source, reversed_at__isnull=True,
        ).exists():
            raise ValidationError("This payment is no longer eligible.")
        if notice.kind in (Kind.ABSENT, Kind.LATE) and not Record.objects.filter(
            student=notice.student, pk=notice.source, status=notice.kind, session__batch_id=notice.attendance_batch_id,
            version=notice.facts.get("record_version"),
        ).exists():
            raise ValidationError("This attendance status changed. Prepare a fresh reminder.")
        if notice.kind == Kind.SUMMARY:
            totals = percentage(Record.objects.filter(
                student=notice.student, session__batch_id=notice.attendance_batch_id,
                session__date__range=(notice.facts["start"], notice.facts["end"]),
            ).aggregate(**counts()))
            if totals != notice.facts["totals"]:
                raise ValidationError("Attendance changed. Prepare a fresh summary.")
        if notice.status == Notice.Status.PREPARED:
            notice.status = Notice.Status.OPENED
            notice.opened_at = timezone.now()
            notice.initiated_by = request.user
            notice.save(update_fields=["status", "opened_at", "initiated_by"])
            self.audit_notice("opened")
        return Response({"url": whatsapp_url(notice.phone, notice.message), **history_row(notice)})


class ReportSent(ScopedNotices):
    @transaction.atomic
    def post(self, request, centre_id, notice_id):
        form = Review(data=request.data)
        form.is_valid(raise_exception=True)
        if not form.validated_data["reviewed"]:
            raise ValidationError("Confirm that you manually sent this message.")
        notice = get_object_or_404(self.notices().select_for_update(of=("self",)), pk=notice_id)
        if notice.status == Notice.Status.PREPARED:
            raise ValidationError("Open WhatsApp before reporting a message as sent.")
        if notice.status == Notice.Status.OPENED:
            notice.status = Notice.Status.SENT
            notice.sent_at = timezone.now()
            notice.sent_by = request.user
            notice.save(update_fields=["status", "sent_at", "sent_by"])
            self.audit_notice("sent")
        return Response(history_row(notice))
