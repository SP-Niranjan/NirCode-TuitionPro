from django.db import migrations
from notifications.defaults import seed_for


def seed(apps, schema_editor):
    alias = schema_editor.connection.alias
    centre = apps.get_model("workspace", "Centre")
    template = apps.get_model("notifications", "Template")
    seed_for(template, centre.objects.using(alias).values_list("pk", flat=True).iterator(), alias)


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial"), ("attendance", "0001_initial"), ("billing", "0002_seed_fee_rules")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
