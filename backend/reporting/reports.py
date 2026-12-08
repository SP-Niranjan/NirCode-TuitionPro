from dataclasses import dataclass

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate, TruncMonth
from rest_framework.exceptions import NotFound, PermissionDenied

from attendance.services import counts, percentage
from billing.models import ZERO
from billing.services import payment_credit
from notifications.services import ATTENDANCE, FEE
from students.models import Student

from .financial import adjustments, bill_totals, collection_groups, collection_totals, movements, payment_rows, total
from .scope import within, window

REPORTS = {
    "Daily payments": ("finance", "cash_day"),
    "Monthly collections": ("finance", "cash_month"),
    "Annual collections": ("finance", "cash_year"),
    "Collection summary": ("finance", "collections"),
    "Student payments": ("finance", "student_payments"),
    "Payment methods": ("finance", "cash_method"),
    "Reversed payments": ("finance", "reversals"),
    "Advance payments": ("finance", "advances"),
    "Outstanding fees": ("finance", "outstanding"),
    "Overdue fees": ("finance", "overdue"),
    "Previous month pending fees": ("finance", "previous"),
    "Standard-wise fees": ("finance", "fees_standard"),
    "Batch-wise fees": ("finance", "fees_batch"),
    "Discounts and concessions": ("finance", "concessions"),
    "Fee adjustments": ("finance", "adjustments"),
    "Student register": ("students", "register"),
    "Admissions": ("students", "admissions"),
    "Active students": ("students", "active"),
    "Inactive and discontinued students": ("students", "inactive"),
    "Students by standard": ("students", "students_standard"),
    "Students by board": ("students", "students_board"),
    "Students by batch": ("students", "students_batch"),
    "Daily attendance": ("attendance", "attendance_day"),
    "Monthly attendance": ("attendance", "attendance_month"),
    "Individual attendance history": ("attendance", "attendance_history"),
    "Batch attendance": ("attendance", "attendance_batch"),
    "Standard attendance": ("attendance", "attendance_standard"),
    "Student attendance percentages": ("attendance", "attendance_student"),
    "Fee reminder history": ("notifications_fee", "fee_history"),
    "Attendance notification history": ("notifications_attendance", "attendance_notices"),
    "Notification activity": ("notifications", "notification_activity"),
}


@dataclass
class Report:
    columns: dict
    rows: object
    summary: dict
    order: tuple
    transform: object = None


def finalized(scope):
    return [
        {"id": key, "label": label, "category": domain.split("_")[0]}
        for label, (domain, key) in REPORTS.items() if permitted(scope, domain)
    ]


def permitted(scope, domain):
    if domain == "finance" or domain == "notifications_fee":
        return scope.finance
    if domain in ("attendance", "notifications_attendance", "students"):
        return scope.attends
    return True


COLLECTION = {"received": "Received", "reversed": "Reversed", "net": "Net collections"}
BILLS = {"expected": "Net billed", "allocated": "Allocated", "pending": "Outstanding"}
ATTENDANCE_COLUMNS = {"present": "Present", "absent": "Absent", "late": "Late", "leave": "Leave",
                      "percentage": "Attendance %"}
IDENTITY = {"student_code": "Student ID", "student_name": "Student"}
BILL_DETAIL = {**IDENTITY, "period": "Billing month", "due_on": "Due date"}
PAYMENT_DETAIL = {"event_date": "Date", "event": "Movement", "reference": "Receipt", **IDENTITY,
                  "channel": "Payment method", "net": "Movement amount"}


def finance_report(scope, key):
    from datetime import timedelta

    dates = window(scope.filters)
    if key.startswith("cash_"):
        payments = scope.payments()
        rows = collection_groups(payments, dates, key.removeprefix("cash_"))
        return Report({"label": "Period or method", **COLLECTION}, rows,
                      collection_totals(payments, dates), ("label",))
    if key in ("collections", "student_payments"):
        payments = scope.payments()
        return Report(PAYMENT_DETAIL, payment_rows(payments, dates),
                      collection_totals(payments, dates), ("-event_date", "reference", "event"))
    if key in ("reversals", "advances"):
        receipts, reversed_rows = movements(scope.payments(), dates)
        if key == "reversals":
            rows = reversed_rows.annotate(event_date=F("reversed_at"), value=F("amount"))
        else:
            rows = payment_credit(receipts.filter(reversed_at__isnull=True)).filter(unapplied__gt=0)
            rows = rows.annotate(event_date=F("paid_on"), value=F("unapplied"))
        columns = {"event_date": "Date", **IDENTITY, "receipt": "Receipt", "method": "Method",
                   "amount": "Original amount", "value": "Reversed amount" if key == "reversals" else "Remaining credit"}
        if key == "reversals":
            columns["reversal_reason"] = "Reversal reason"
        return Report(columns, rows.annotate(student_code=F("student__code"), student_name=F("student__full_name")).values(*columns),
                      {"value": total(rows, "value")}, ("-event_date", "receipt"))
    if key in ("concessions", "adjustments"):
        rows, summary = adjustments(scope, dates, concessions=key == "concessions")
        columns = {"created_at": "Recorded", **IDENTITY, "period": "Billing month",
                   "kind": "Adjustment type", "amount": "Amount", "reason": "Reason"}
        annotated = rows.annotate(student_code=F("bill__student__code"), student_name=F("bill__student__full_name"),
                                  period=F("bill__period")).values(*columns)
        totals = {"amount": sum(summary.values(), ZERO), **summary}
        return Report(columns, annotated, totals, ("-created_at", "pk"))
    rows = scope.bills(dates)
    if key in ("outstanding", "overdue", "previous"):
        rows = rows.filter(outstanding__gt=0)
        if key == "overdue":
            rows = rows.filter(due_on__lt=scope.today)
        if key == "previous":
            month = scope.filters.get("month", scope.today.replace(day=1))
            previous = (month - timedelta(days=1)).replace(day=1)
            filters = {name: value for name, value in scope.filters.items() if name != "month"}
            rows = scope.bills(window(filters)).filter(period=previous, outstanding__gt=0)
    summary = bill_totals(rows)
    if key in ("fees_standard", "fees_batch"):
        label = "student__standard" if key == "fees_standard" else "student__batch__name"
        grouped = rows.annotate(label=F(label)).values("label").annotate(
            expected=Sum("total"), allocated=Sum("paid"), pending=Sum("outstanding"),
        )
        return Report({"label": "Standard or batch", **BILLS}, grouped, summary, ("label",))
    detail = rows.annotate(student_code=F("student__code"), student_name=F("student__full_name"),
                           expected=F("total"), allocated=F("paid"), pending=F("outstanding"))
    return Report({**BILL_DETAIL, **BILLS}, detail.values(*BILL_DETAIL, *BILLS), summary, ("due_on", "pk"))


def student_report(scope, key):
    rows = within(scope.students(), "admission_date", window(scope.filters))
    if key == "active":
        rows = rows.filter(status=Student.Status.ACTIVE)
    if key == "inactive":
        rows = rows.exclude(status=Student.Status.ACTIVE)
    summary = {"count": rows.count()}
    dimensions = {"students_standard": "standard", "students_board": "board__name", "students_batch": "batch__name"}
    if key in dimensions:
        grouped = rows.annotate(label=F(dimensions[key])).values("label").annotate(count=Count("pk"))
        return Report({"label": "Group", "count": "Students"}, grouped, summary, ("label",))
    columns = {"code": "Student ID", "full_name": "Student", "standard": "Standard", "board_name": "Board",
               "batch_name": "Batch", "admission_date": "Admission date", "status": "Status"}
    if scope.manager:
        columns.update({"school_name": "School", "medium_name": "Medium", "date_of_birth": "Date of birth",
                        "gender": "Gender", "address": "Address", "archived_at": "Archived at",
                        "remarks": "Remarks", "guardian_name": "Primary guardian", "guardian_phone": "Primary phone"})
        from django.db.models import OuterRef, Subquery
        from students.models import Guardian
        guardian = Guardian.objects.filter(student=OuterRef("pk")).order_by("position", "pk")
        rows = rows.annotate(medium_name=F("medium__name"),
                             guardian_name=Subquery(guardian.values("name")[:1]),
                             guardian_phone=Subquery(guardian.values("phone")[:1]))
    rows = rows.annotate(board_name=F("board__name"), batch_name=F("batch__name")).values(*columns)
    return Report(columns, rows, summary, ("-admission_date", "pk") if key == "admissions" else ("full_name", "pk"))


def attendance_report(scope, key):
    rows = within(scope.attendance(), "session__date", window(scope.filters))
    summary = percentage(rows.aggregate(**counts()))
    if key == "attendance_history":
        columns = {"date": "Date", "batch_name": "Batch", **IDENTITY, "standard": "Standard",
                   "status": "Status", "remarks": "Remarks"}
        items = rows.annotate(date=F("session__date"), batch_name=F("session__batch_name"),
                              student_code=F("student__code"), student_name=F("student__full_name")).values(*columns)
        return Report(columns, items, summary, ("-date", "pk"))
    groups = {"attendance_day": F("session__date"), "attendance_month": TruncMonth("session__date"),
              "attendance_batch": F("session__batch__name"), "attendance_standard": F("standard"),
              "attendance_student": F("student__code")}
    label = groups[key]
    columns = {"label": "Group", **ATTENDANCE_COLUMNS}
    if key == "attendance_student":
        columns = {"label": "Student ID", "student_name": "Student", **ATTENDANCE_COLUMNS}
        rows = rows.annotate(student_name=F("student__full_name")).annotate(label=label).values("label", "student_name")
    else:
        rows = rows.annotate(label=label).values("label")
    return Report(columns, rows.annotate(**counts()), summary, ("label",),
                  lambda row: {**row, **percentage({field: row[field] for field in counts()})})


def notice_counts(rows):
    return rows.aggregate(prepared=Count("pk"), opened=Count("opened_at"),
                          sent=Count("sent_at"), delivered=Count("delivered_at"))


def notification_events(rows, dates, monthly=False):
    events = {"prepared": "prepared_at", "opened": "opened_at", "sent": "sent_at", "delivered": "delivered_at"}
    totals = dict.fromkeys(events, 0)
    grouped = {}
    truncate = TruncMonth if monthly else TruncDate
    for name, field in events.items():
        matching = within(rows.filter(**{field + "__isnull": False}), field + "__date", dates)
        for row in matching.annotate(bucket=truncate(field)).values("bucket").annotate(count=Count("pk")):
            key = str(row["bucket"])[:7 if monthly else 10]
            grouped.setdefault(key, {"date": key, **dict.fromkeys(events, 0)})[name] = row["count"]
            totals[name] += row["count"]
    return list(grouped.values()), totals


def notice_report(scope, key):
    dates = window(scope.filters)
    rows = scope.notices()
    if key == "notification_activity":
        columns = {"prepared": "Prepared", "opened": "WhatsApp opened", "sent": "Reported sent",
                   "delivered": "Confirmed delivery"}
        items, summary = notification_events(rows, dates)
        return Report({"date": "Activity date", **columns}, items, summary, ("-date",))
    rows = within(rows, "prepared_at__date", dates).filter(kind__in=FEE if key == "fee_history" else ATTENDANCE)
    summary = notice_counts(rows)
    detail = {"prepared_at": "Prepared at", **IDENTITY, "kind": "Notification type", "status": "Current status",
              "opened_at": "WhatsApp opened", "sent_at": "Reported sent", "delivered_at": "Confirmed delivery"}
    items = rows.annotate(student_code=F("student__code"), student_name=F("student__full_name")).values(*detail)
    return Report(detail, items, summary, ("-prepared_at", "pk"))


def make_report(scope, key):
    domain = next((domain for domain, report_id in REPORTS.values() if report_id == key), None)
    if domain is None:
        raise NotFound()
    if not permitted(scope, domain):
        raise PermissionDenied()
    factory = {"finance": finance_report, "students": student_report,
               "attendance": attendance_report}.get(domain, notice_report)
    return factory(scope, key)
