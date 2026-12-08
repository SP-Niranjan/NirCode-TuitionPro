from collections import defaultdict

from django.db.models import CharField, F, Sum, Value
from django.db.models.functions import TruncDate, TruncMonth, TruncYear

from billing.models import FeeAdjustment, Payment, ZERO
from billing.services import payment_credit

from .scope import within


def total(query, field):
    return query.aggregate(aggregate_total=Sum(field))["aggregate_total"] or ZERO


def bill_totals(rows):
    result = rows.aggregate(expected=Sum("total"), allocated=Sum("paid"), pending=Sum("outstanding"))
    return {key: value or ZERO for key, value in result.items()}


def movements(payments, limits):
    return (
        within(payments, "paid_on", limits),
        within(payments.filter(reversed_at__isnull=False), "reversed_at__date", limits),
    )


def collection_totals(payments, limits):
    receipts, reversals = movements(payments, limits)
    gross, reversed_amount = total(receipts, "amount"), total(reversals, "amount")
    return {"received": gross, "reversed": reversed_amount, "net": gross - reversed_amount}


def collection_groups(payments, limits, grouping):
    receipts, reversals = movements(payments, limits)
    aggregate = defaultdict(lambda: {"received": ZERO, "reversed": ZERO})
    labels = dict(Payment.Method.choices)
    for index, (rows, column) in enumerate(((receipts, "received"), (reversals, "reversed"))):
        field = "paid_on" if index == 0 else "reversed_at"
        if grouping == "method":
            group = F("method")
        elif grouping == "day":
            group = F("paid_on") if index == 0 else TruncDate(field)
        else:
            group = (TruncYear if grouping == "year" else TruncMonth)(field)
        for row in rows.annotate(bucket=group).values("bucket").annotate(value=Sum("amount")):
            key = row["bucket"]
            if grouping == "method":
                key = labels[key]
            else:
                key = str(key)[:{"day": 10, "month": 7, "year": 4}[grouping]]
            aggregate[key][column] = row["value"]
    return [{"label": key, **value, "net": value["received"] - value["reversed"]}
            for key, value in sorted(aggregate.items())]


def payment_rows(payments, limits):
    receipts, reversals = movements(payments, limits)
    columns = ("event_date", "event", "reference", "student_name", "student_code", "channel", "net")
    shared = {"reference": F("receipt"), "student_name": F("student__full_name"),
              "student_code": F("student__code"), "channel": F("method")}
    credit = receipts.annotate(**shared, event_date=F("paid_on"), event=Value("Receipt", output_field=CharField()),
                               net=F("amount")).values(*columns)
    debit = reversals.annotate(**shared, event_date=TruncDate("reversed_at"),
                               event=Value("Reversal", output_field=CharField()), net=-F("amount")).values(*columns)
    return credit.union(debit, all=True)


def adjustments(scope, limits, concessions=False):
    rows = FeeAdjustment.objects.filter(bill__in=scope.bills().values("pk")).order_by()
    if concessions:
        rows = rows.filter(kind__in=("discount", "concession"))
    rows = within(rows, "created_at__date", limits)
    totals = {row["kind"]: row["value"] for row in rows.values("kind").annotate(value=Sum("amount"))}
    return rows, totals
