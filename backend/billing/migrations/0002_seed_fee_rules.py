from datetime import date
from decimal import Decimal

from django.db import migrations


def seed(apps, schema_editor):
    centre_model = apps.get_model("workspace", "Centre")
    options_model = apps.get_model("students", "AcademicOption")
    rule_model = apps.get_model("billing", "FeeRule")
    alias = schema_editor.connection.alias
    entries = [
        ("LKG–5 · Matriculation Tamil", "200.00", 0, 6, "Matriculation", "Tamil"),
        ("LKG–5 · Matriculation English", "200.00", 0, 6, "Matriculation", "English"),
        ("LKG–5 · CBSE", "500.00", 0, 6, "CBSE", None),
        ("6–12 · All boards", "1000.00", 7, 13, None, None),
    ]
    for centre_id in centre_model.objects.using(alias).values_list("pk", flat=True).iterator():
        options = {(kind, name): pk for kind, name, pk in
                   options_model.objects.using(alias).filter(centre_id=centre_id).values_list("kind", "name", "pk")}
        rows = []
        for name, amount, first, last, board, medium in entries:
            if (board and ("board", board) not in options) or (medium and ("medium", medium) not in options):
                continue
            rows.append(rule_model(
                centre_id=centre_id, name=name, amount=Decimal(amount), kind="monthly",
                starts_on=date(2000, 1, 1), standard_from=first, standard_to=last,
                board_id=options.get(("board", board)), medium_id=options.get(("medium", medium)),
            ))
        rule_model.objects.using(alias).bulk_create(rows)


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial"), ("students", "0002_default_academic_options")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
