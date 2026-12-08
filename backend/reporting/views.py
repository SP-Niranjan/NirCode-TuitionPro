from datetime import date, timedelta
from decimal import Decimal
from itertools import chain

from django.db import connection, transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncMonth
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from attendance.services import counts, percentage
from billing.models import ZERO
from billing.services import payment_credit
from notifications.models import Notice
from students.exports import export_table
from students.models import AcademicOption, STANDARDS, Student
from workspace.models import Centre

from .financial import bill_totals, collection_groups, collection_totals, total
from .reports import finalized, make_report, notification_events
from .scope import Scope, month_edges, window, within

SUMMARY_LABELS = {
    "received": "Received", "reversed": "Reversed", "net": "Net collections", "expected": "Net billed",
    "allocated": "Allocated to bills", "pending": "Outstanding", "value": "Total amount", "amount": "Adjustment total",
    "count": "Students", "prepared": "Prepared", "opened": "WhatsApp opened", "sent": "Reported sent",
    "delivered": "Confirmed delivery", "percentage": "Attendance %",
}


def summary_label(key):
    return SUMMARY_LABELS.get(key, key.capitalize())


def exact(value):
    if isinstance(value, Decimal):
        return format(value, ".2f")
    if isinstance(value, dict):
        return {key: exact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [exact(item) for item in value]
    return value


def money_metrics(**values):
    return [{"label": label.replace("_", " ").capitalize(), "value": value, "money": True}
            for label, value in values.items()]


def count_metrics(values):
    return [{"label": key.replace("_", " ").capitalize(), "value": value} for key, value in values.items()]


def chart(title, rows, fields, money=False):
    return {"title": title, "labels": [str(row["label"]) for row in rows],
            "series": [{"label": name, "values": [row.get(key, 0) for row in rows]}
                       for key, name in fields.items()], "money": money}


def distribution(query, field):
    return list(query.annotate(label=F(field)).values("label").annotate(value=Count("pk")).order_by("label"))


def activity(query, columns):
    return [list(row) for row in query.values_list(*columns)[:5]]


class Catalog(Scope):
    def get(self, request, centre_id):
        return Response({"reports": finalized(self), "batches": list(self.batches().order_by("name").values("id", "name")),
                         "standards": [key for key, _ in STANDARDS], "today": self.today})


class Dashboard(Scope):
    def post(self, request, centre_id):
        today = self.today
        month = self.filters.get("month", self.filters.get("date_to", today)).replace(day=1)
        start = date(today.year - (today.month <= 11), (today.month + 1) % 12 or 12, 1)
        limits = window(self.filters, (start, today))
        metrics, charts, activities = [], [], []
        if self.attends:
            students = self.students()
            enrollment = students.aggregate(total_students=Count("pk"), active_students=Count("pk", filter=Q(status=Student.Status.ACTIVE)),
                                            inactive_students=Count("pk", filter=Q(status=Student.Status.INACTIVE)),
                                            discontinued_students=Count("pk", filter=Q(status=Student.Status.DISCONTINUED)))
            metrics.extend(count_metrics(enrollment))
            for name, field in (("Students by standard", "standard"), ("Educational boards", "board__name"),
                                ("Students by batch", "batch__name")):
                rows = distribution(students, field)
                if field == "standard":
                    rank = {name: index for index, (name, _) in enumerate(STANDARDS)}
                    rows.sort(key=lambda row: rank[row["label"]])
                charts.append(chart(name, rows, {"value": "Students"}))
            attendance = self.attendance()
            today_counts = percentage(attendance.filter(session__date=today).aggregate(**counts()))
            metrics.extend(count_metrics({f"today_{field}": value for field, value in today_counts.items() if field != "percentage"}))
            metrics.append({"label": "Today’s attendance rate", "value": today_counts["percentage"], "percent": True})
            scoped = within(attendance, "session__date", limits)
            series = {key: key.capitalize() for key in counts()}
            for title, label in (("Attendance trend", TruncMonth("session__date")),
                                 ("Attendance by batch", F("session__batch__name"))):
                grouped = scoped.annotate(label=label).values("label").annotate(**counts()).order_by("label")
                data = [{**row, "label": str(row["label"])[:7]} for row in grouped] if title == "Attendance trend" else list(grouped)
                charts.append(chart(title, data, series))
            activities.append({"title": "Recent attendance", "headers": ["Date", "Student", "Batch", "Status"],
                               "rows": activity(scoped.order_by("-session__date", "-pk"),
                                                ("session__date", "student__full_name", "session__batch_name", "status"))})
        if self.finance:
            finance_charts, finance_activities, finance_metrics = self.financial_dashboard(month, limits)
            metrics.extend(finance_metrics)
            charts.extend(finance_charts)
            activities.extend(finance_activities)
        notices = within(self.notices(), "prepared_at__date", limits)
        metrics.extend(count_metrics({"pending_parent_reminders": notices.filter(status__in=("prepared", "opened")).count()}))
        notice_series = {"prepared": "Prepared", "opened": "Opened", "sent": "Reported sent", "delivered": "Confirmed delivery"}
        grouped, _ = notification_events(self.notices(), limits, monthly=True)
        charts.append(chart("Notification activity", [{**row, "label": row["date"]}
                                                       for row in sorted(grouped, key=lambda row: row["date"])], notice_series))
        activities.append({"title": "Recent notifications", "headers": ["Prepared at", "Student", "Type", "Status"],
                           "rows": activity(notices.order_by("-prepared_at", "-pk"),
                                            ("prepared_at", "student__full_name", "kind", "status"))})
        return Response(exact({"month": month, "date": today, "metrics": metrics, "charts": charts, "activity": activities}))

    def financial_dashboard(self, month, limits):
        today = self.today
        payments, bills = self.payments(), self.bills()
        month_range = month_edges(month)
        balances = bill_totals(self.bills(month_range))
        monthly_cash = collection_totals(payments, month_range)
        metrics = money_metrics(
            expected_monthly_fees=balances["expected"], monthly_collected_fees=monthly_cash["net"],
            allocated_to_monthly_bills=balances["allocated"], monthly_pending_fees=balances["pending"],
            total_outstanding_fees=total(bills, "outstanding"),
            overdue_fees=total(bills.filter(due_on__lt=today), "outstanding"),
            advance_payment_balances=total(payment_credit(payments.filter(reversed_at__isnull=True)), "unapplied"),
        )
        trend = collection_groups(payments, limits, "month")
        cohorts = self.bills(limits).values("period").annotate(
            expected=Sum("total"), allocated=Sum("paid"), pending=Sum("outstanding"),
        ).order_by("period")
        comparison_by_month = {row["label"]: {"label": row["label"], "net": row["net"]} for row in trend}
        for row in cohorts:
            key = row["period"].isoformat()[:7]
            comparison_by_month.setdefault(key, {"label": key}).update(row)
        comparison = [comparison_by_month[key] for key in sorted(comparison_by_month)]
        charts = [
            chart("Monthly collection trend", trend, {"received": "Receipts", "net": "Net collections"}, True),
            chart("Expected vs collected fees", comparison, {"expected": "Net billed", "net": "Net cash collected", "allocated": "Allocated"}, True),
            chart("Pending fees by billing month", comparison, {"pending": "Outstanding"}, True),
            chart("Annual revenue trend", collection_groups(payments, window(self.filters), "year"), {"net": "Net collections"}, True),
            chart("Payment method distribution", collection_groups(payments, limits, "method"), {"net": "Net collections"}, True),
        ]
        active = within(payments, "paid_on", limits).filter(reversed_at__isnull=True)
        upcoming = bills.filter(due_on__range=(today, today + timedelta(days=7)), outstanding__gt=0)
        items = [
            {"title": "Recent payments", "headers": ["Date", "Student", "Method", "Amount"], "money": [3],
             "rows": activity(active.order_by("-paid_on", "-pk"), ("paid_on", "student__full_name", "method", "amount"))},
            {"title": "Upcoming fee due dates", "headers": ["Due date", "Student", "Billing month", "Outstanding"], "money": [3],
             "rows": activity(upcoming.order_by("due_on", "pk"),
                              ("due_on", "student__full_name", "period", "outstanding"))},
        ]
        return charts, items, metrics


class Reports(Scope):
    @transaction.atomic
    def post(self, request, centre_id, kind, extension=None):
        # Use one consistent snapshot for row pages, totals and exports.
        # Test cases and callers already inside a transaction retain their existing isolation level.
        if not connection.savepoint_ids:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        report = make_report(self, kind)
        rows = report.rows
        sortable = [key for key in report.columns if not (key == "percentage" and report.transform)]
        order = report.order
        if sort := self.filters.get("sort"):
            if sort.removeprefix("-") not in sortable:
                raise ValidationError({"sort": "Select a supported report column."})
            order = (sort, *(field for field in order if field.lstrip("-") != sort.lstrip("-")))
        if isinstance(rows, list):
            for field in reversed(order):
                rows.sort(key=lambda row: row[field.lstrip("-")], reverse=field.startswith("-"))
        else:
            rows = rows.order_by(*order)

        def result(row):
            return report.transform(row) if report.transform else row

        if extension:
            if extension not in ("csv", "xlsx"):
                raise NotFound()
            source = iter(rows) if isinstance(rows, list) else rows.iterator(chunk_size=500)
            records = ([result(row)[key] for key in report.columns] for row in source)
            totals = ([summary_label(key), value] for key, value in report.summary.items())
            return export_table(report.columns.values(), chain(records, [["Summary metric", "Value"]], totals), extension, kind)
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(rows, request, view=self)
        response = paginator.get_paginated_response(exact([result(row) for row in page]))
        response.data.update(columns=report.columns, sortable=sortable,
                             summary=[{"label": summary_label(key), "value": exact(value),
                                       "money": isinstance(value, Decimal), "percent": key == "percentage"}
                                      for key, value in report.summary.items()])
        return response


class PlatformDashboard(APIView):
    def get(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied()
        centres = Centre.objects.aggregate(total=Count("pk"), active=Count("pk", filter=Q(is_active=True)))
        rows = Centre.objects.annotate(active_students=Count("student", filter=Q(student__status=Student.Status.ACTIVE))).order_by(
            "name", "pk",
        ).values("id", "name", "is_active", "active_students")
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(rows, request, view=self)
        response = paginator.get_paginated_response(list(page))
        response.data["centres"] = centres
        response["Cache-Control"] = "private, no-store"
        return response
