from django.db import migrations


def seed(apps, schema_editor):
    centre_model = apps.get_model("workspace", "Centre")
    option_model = apps.get_model("students", "AcademicOption")
    alias = schema_editor.connection.alias
    defaults = [
        ("board", "Matriculation"), ("board", "CBSE"), ("board", "State Board"),
        ("medium", "Tamil"), ("medium", "English"),
    ]
    for centre_id in centre_model.objects.using(alias).values_list("pk", flat=True).iterator():
        option_model.objects.using(alias).bulk_create([
            option_model(centre_id=centre_id, kind=kind, name=name) for kind, name in defaults
        ], ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [("students", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
