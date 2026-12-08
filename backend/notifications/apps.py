from django.apps import AppConfig
from django.db.models.signals import post_save


def seed_new_centre(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        from .defaults import seed_for
        from .models import Template

        seed_for(Template, [instance.pk], using)


class NotificationsConfig(AppConfig):
    name = "notifications"

    def ready(self):
        from workspace.models import Centre

        post_save.connect(seed_new_centre, sender=Centre, dispatch_uid="notifications.seed_templates")
