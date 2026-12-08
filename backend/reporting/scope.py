from calendar import monthrange
from datetime import date, datetime, time, timedelta

from django.db.models import F, Q
from django.utils import timezone
from rest_framework import serializers

from attendance.models import Record
from billing.models import MonthlyBill, Payment
from billing.serializers import validate_period, validate_year
from billing.services import bill_balances
from notifications.models import Notice
from notifications.services import ATTENDANCE, FEE, Kind
from students.models import Batch, STANDARDS, Student
from students.views import CentreStudentsView
from workspace.models import Membership


class Filters(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    month = serializers.DateField(required=False)
    academic_year = serializers.CharField(max_length=9, required=False)
    standard = serializers.ChoiceField(choices=STANDARDS, required=False)
    batch = serializers.IntegerField(min_value=1, required=False)
    student = serializers.UUIDField(required=False)
    q = serializers.CharField(max_length=160, allow_blank=True, required=False)
    sort = serializers.CharField(max_length=48, required=False)

    validate_month = staticmethod(validate_period)
    validate_academic_year = staticmethod(validate_year)

    def validate(self, data):
        lower, upper = date(2000, 1, 1), date(9998, 12, 31)
        for key in ("date_from", "date_to"):
            if key in data and not lower <= data[key] <= upper:
                raise serializers.ValidationError({key: "Use a year between 2000 and 9998."})
        if data.get("academic_year") and not 2000 <= int(data["academic_year"][:4]) <= 9997:
            raise serializers.ValidationError({"academic_year": "Use an academic year between 2000 and 9998."})
        if data.get("date_from", lower) > data.get("date_to", upper):
            raise serializers.ValidationError("The end date must follow the start date.")
        return data


def window(filters, default=None):
    starts, ends = [], []
    if month := filters.get("month"):
        starts.append(month)
        ends.append(month.replace(day=monthrange(month.year, month.month)[1]))
    if year := filters.get("academic_year"):
        first = int(year[:4])
        starts.append(date(first, 6, 1))
        ends.append(date(first + 1, 5, 31))
    if "date_from" in filters:
        starts.append(filters["date_from"])
    if "date_to" in filters:
        ends.append(filters["date_to"])
    if not starts and not ends and default:
        return default
    return max(starts, default=None), min(ends, default=None)


def within(query, field, limits):
    start, end = limits
    if field.endswith("_at__date"):
        field = field.removesuffix("__date")
        if start:
            query = query.filter(**{field + "__gte": timezone.make_aware(datetime.combine(start, time.min))})
        if end:
            query = query.filter(**{field + "__lt": timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min))})
        return query
    if start:
        query = query.filter(**{field + "__gte": start})
    if end:
        query = query.filter(**{field + "__lte": end})
    return query


def month_edges(today):
    return today.replace(day=1), today.replace(day=monthrange(today.year, today.month)[1])


class Scope(CentreStudentsView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.today = timezone.localdate()
        self.finance = self.manager or self.role == Membership.Role.ACCOUNTANT
        self.attends = self.manager or self.role == Membership.Role.TEACHER
        self.filters = {}
        if request.method == "POST":
            form = Filters(data=request.data)
            form.is_valid(raise_exception=True)
            self.filters = form.validated_data

    def batches(self):
        rows = Batch.objects.filter(centre=self.centre)
        if not self.attends or self.manager:
            return rows
        return rows.filter(teacher__user=self.request.user, teacher__centre=self.centre,
                           teacher__role=Membership.Role.TEACHER)

    def students(self, *, demographics=True):
        rows = Student.objects.filter(centre=self.centre)
        if self.role == Membership.Role.TEACHER:
            rows = rows.filter(batch__in=self.batches(), archived_at__isnull=True)
        if q := self.filters.get("q"):
            rows = rows.filter(Q(code__icontains=q) | Q(full_name__icontains=q))
        if target := self.filters.get("student"):
            rows = rows.filter(pk=target)
        if demographics:
            for name in ("standard", "batch"):
                if name in self.filters:
                    rows = rows.filter(**{name: self.filters[name]})
        return rows.order_by()

    def bills(self, date_limits=None):
        rows = bill_balances(MonthlyBill.objects.filter(student__in=self.students()).order_by())
        if year := self.filters.get("academic_year"):
            rows = rows.filter(academic_year=year)
        return within(rows, "period", date_limits) if date_limits else rows

    def payments(self):
        return Payment.objects.filter(centre=self.centre, student__in=self.students()).order_by()

    def attendance(self):
        rows = Record.objects.filter(student__in=self.students(demographics=False),
                                     session__batch__in=self.batches()).order_by()
        if self.role == Membership.Role.TEACHER:
            rows = rows.filter(student__batch=F("session__batch"))
        if batch := self.filters.get("batch"):
            rows = rows.filter(session__batch=batch)
        if standard := self.filters.get("standard"):
            rows = rows.filter(standard=standard)
        return rows

    def notices(self):
        rows = Notice.objects.filter(centre=self.centre, student__in=self.students()).order_by()
        if self.role == Membership.Role.TEACHER:
            rows = rows.filter(kind__in=ATTENDANCE, attendance_batch_id=F("student__batch_id"))
        if self.role == Membership.Role.ACCOUNTANT:
            rows = rows.filter(kind__in=FEE | {Kind.PAYMENT})
        return rows
