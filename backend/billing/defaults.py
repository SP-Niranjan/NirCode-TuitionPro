from datetime import date
from decimal import Decimal

from django.db.models.signals import post_save

from students.models import AcademicOption
from workspace.models import Centre

from .models import FeeRule


def seed_fee_defaults(centre, using):
    options = {(row.kind, row.name): row.pk for row in AcademicOption.objects.using(using).filter(centre=centre)}
    entries = [
        ("LKG–5 · Matriculation Tamil", "200.00", 0, 6, "Matriculation", "Tamil"),
        ("LKG–5 · Matriculation English", "200.00", 0, 6, "Matriculation", "English"),
        ("LKG–5 · CBSE", "500.00", 0, 6, "CBSE", None),
        ("6–12 · All boards", "1000.00", 7, 13, None, None),
    ]
    for name, amount, first, last, board, medium in entries:
        if board and ("board", board) not in options or medium and ("medium", medium) not in options:
            continue
        FeeRule.objects.using(using).create(
            centre=centre, name=name, amount=Decimal(amount), kind="monthly",
            starts_on=date(2000, 1, 1), standard_from=first, standard_to=last,
            board_id=options.get(("board", board)), medium_id=options.get(("medium", medium)),
        )


def seed_new_centre(sender, instance, raw, created, using, **kwargs):
    if created and not raw:
        seed_fee_defaults(instance, using)


def register():
    post_save.connect(seed_new_centre, sender=Centre, dispatch_uid="seed_billing_defaults")
