from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Count, Q

from .models import Record


def counts():
    return {status: Count("pk", filter=Q(status=status)) for status in Record.Status.values}


def percentage(totals):
    attended = totals["present"] + totals["late"]
    denominator = attended + totals["absent"]
    rate = str((Decimal(100) * attended / denominator).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)) if denominator else None
    return {**totals, "percentage": rate}


def notification_context(record):
    """Return attendance facts for the optional Phase 5 notification adapter."""
    return {"centre": str(record.student.centre_id), "student": str(record.student_id),
            "record": record.pk, "date": record.session.date.isoformat(),
            "status": record.status, "version": record.version}
