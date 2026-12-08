from django.apps import AppConfig
from django.db.models.signals import post_save


def initialize_catalog(sender, instance, created, raw, using, **kwargs):
    if not created or raw:
        return
    from .models import AcademicOption, DEFAULT_OPTIONS

    AcademicOption.objects.using(using).bulk_create([
        AcademicOption(centre=instance, kind=kind, name=name)
        for kind, names in DEFAULT_OPTIONS.items()
        for name in names
    ], ignore_conflicts=True)


class StudentsConfig(AppConfig):
    name = "students"

    def ready(self):
        from workspace.models import Centre

        post_save.connect(initialize_catalog, sender=Centre, dispatch_uid="seed_centre_catalog")
