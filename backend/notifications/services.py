import re
from datetime import timedelta
from urllib.parse import quote

from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from attendance.models import Record
from attendance.services import counts, percentage
from billing.models import MonthlyBill, Payment, ZERO
from billing.services import bill_balances
from students.models import Student
from workspace.models import Membership

from .models import Kind

FEE = {Kind.MONTHLY, Kind.PENDING, Kind.OVERDUE, Kind.PREVIOUS, Kind.UPCOMING}
ATTENDANCE = {Kind.ABSENT, Kind.LATE, Kind.SUMMARY}
CATEGORIES = {**dict.fromkeys(FEE, "fee"), **dict.fromkeys(ATTENDANCE, "attendance"),
              Kind.PAYMENT: "payment", Kind.ANNOUNCEMENT: "announcement"}
COMMON = {"student_name", "guardian_name", "standard", "tuition_centre_name"}
VARIABLES = {
    "fee": COMMON | {"pending_amount", "billing_month", "due_date", "previous_outstanding"},
    "attendance": COMMON | {"attendance_status", "attendance_date"},
    "payment": COMMON | {"payment_amount", "payment_reference", "billing_month", "payment_date"},
    "announcement": COMMON,
}
TOKEN = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
TAMIL = {"present": "வருகை", "absent": "வரவில்லை", "late": "தாமதம்", "leave": "விடுப்பு"}


def validate_template(category, body):
    unknown = set(TOKEN.findall(body)) - VARIABLES[category]
    rest = TOKEN.sub("", body)
    if unknown or "{" in rest or "}" in rest:
        raise ValidationError({"body": "Use only the listed variables in single braces."})


def render(template, context):
    validate_template(template.category, template.body)
    message = TOKEN.sub(lambda match: context[match[1]], template.body)
    if len(message) > 2000:
        raise ValidationError("The rendered message exceeds 2,000 characters.")
    return message


def phone_number(value):
    if not value or not re.fullmatch(r"\+?[0-9\s().-]+", value):
        raise ValidationError("The guardian has no valid mobile number.")
    compact = re.sub(r"[\s().-]", "", value)
    international = compact.startswith(("+", "00"))
    digits = compact[1:] if compact.startswith("+") else compact[2:] if compact.startswith("00") else compact
    if not international:
        if re.fullmatch(r"0?[6-9][0-9]{9}", digits):
            digits = "91" + digits[-10:]
        elif not re.fullmatch(r"91[6-9][0-9]{9}", digits):
            raise ValidationError("Use a valid Indian mobile or an international number starting with +.")
    if not re.fullmatch(r"[1-9][0-9]{7,14}", digits) or digits.startswith("91") and not re.fullmatch(r"91[6-9][0-9]{9}", digits):
        raise ValidationError("The guardian mobile number is not valid for WhatsApp.")
    return digits


def whatsapp_url(phone, message):
    return f"https://wa.me/{phone}?text={quote(message, safe='')}"


def allowed_students(centre, user, role):
    rows = Student.objects.filter(centre=centre, archived_at__isnull=True)
    if role == Membership.Role.TEACHER:
        rows = rows.filter(batch__centre=centre, batch__teacher__user=user,
                           batch__teacher__centre=centre, batch__teacher__role=Membership.Role.TEACHER)
    return rows


def window(kind, values):
    today = timezone.localdate()
    month = today.replace(day=1)
    return (values.get("date_from") or (month if kind == Kind.SUMMARY else today),
            values.get("date_to") or today)


def candidates(kind, students, values):
    today = timezone.localdate()
    if q := values.get("q"):
        students = students.filter(Q(full_name__icontains=q) | Q(code__icontains=q))
    if batch := values.get("batch"):
        students = students.filter(batch_id=batch)
    if standard := values.get("standard"):
        students = students.filter(standard=standard)
    if kind in FEE:
        rows = bill_balances(MonthlyBill.objects.filter(student__in=students)).filter(outstanding__gt=0)
        month = today.replace(day=1)
        period = values.get("period")
        if kind == Kind.MONTHLY:
            period = period or month
        if kind == Kind.PREVIOUS:
            period = period or (month - timedelta(days=1)).replace(day=1)
        if period:
            rows = rows.filter(period=period)
        if kind == Kind.OVERDUE:
            rows = rows.filter(due_on__lt=today)
        if kind == Kind.UPCOMING:
            rows = rows.filter(due_on__range=(today, today + timedelta(days=7)))
        return rows.select_related("student").order_by("due_on", "student__full_name", "pk")
    if kind == Kind.PAYMENT:
        rows = Payment.objects.filter(student__in=students, reversed_at__isnull=True)
        if start := values.get("date_from"):
            rows = rows.filter(paid_on__gte=start)
        if end := values.get("date_to"):
            rows = rows.filter(paid_on__lte=end)
        return rows.select_related("student")
    if kind in ATTENDANCE:
        start, end = window(kind, values)
        records = Record.objects.filter(student__in=students, session__batch_id=F("student__batch_id"),
                                        session__date__range=(start, end))
        if kind == Kind.SUMMARY:
            return students.filter(pk__in=records.values("student_id"))
        return records.filter(status=kind).select_related("student", "session").order_by("-session__date", "pk")
    return students


def student_for(kind, row):
    return row if kind in (Kind.SUMMARY, Kind.ANNOUNCEMENT) else row.student


def context_for(kind, row, guardian, centre, values, language):
    student = student_for(kind, row)
    message = {"student_name": student.full_name, "guardian_name": guardian.name,
               "tuition_centre_name": centre.name, "standard": student.standard}
    attendance_batch = None
    source = str(row.pk)
    info = {}
    if kind in FEE:
        unpaid = bill_balances(student.bills.filter(period__lt=row.period)).values_list("outstanding", flat=True)
        previous = sum(unpaid, ZERO)
        message.update(pending_amount=f"₹{row.outstanding:.2f}", billing_month=row.period.isoformat()[:7],
                       due_date=row.due_on.isoformat(), previous_outstanding=f"₹{previous:.2f}")
        info.update(balance=str(row.outstanding), due_date=row.due_on.isoformat(), earlier=str(previous))
    elif kind == Kind.PAYMENT:
        message.update(payment_amount=f"₹{row.amount:.2f}", payment_reference=row.receipt,
                       billing_month=(row.billing_period or row.paid_on).isoformat()[:7], payment_date=row.paid_on.isoformat())
    elif kind in (Kind.ABSENT, Kind.LATE):
        attendance_batch = row.session.batch_id
        message.update(attendance_status=TAMIL[row.status] if language == "ta" else row.get_status_display(),
                       attendance_date=row.session.date.isoformat(), standard=row.standard)
        info["record_version"] = row.version
    elif kind == Kind.SUMMARY:
        attendance_batch = student.batch_id
        start, end = window(kind, values)
        totals = percentage(Record.objects.filter(student=student, session__batch_id=attendance_batch,
                                                  session__date__range=(start, end)).aggregate(**counts()))
        labels = TAMIL if language == "ta" else dict(Record.Status.choices)
        summary = ", ".join(f"{labels[status]} {totals[status]}" for status in Record.Status.values)
        if totals["percentage"] is not None:
            summary += f" ({totals['percentage']}%)"
        message.update(attendance_status=summary, attendance_date=f"{start} – {end}")
        source = f"{student.pk}:{start}:{end}"
        info.update(start=start.isoformat(), end=end.isoformat(), totals=totals)
    else:
        source = f"{student.pk}:{timezone.localdate()}"
    return message, source, attendance_batch, info
