from django.core.management.base import BaseCommand, CommandError

from students.models import PhotoDeletion
from students.photos import process_deletion


class Command(BaseCommand):
    help = "Retry queued removal of replaced and deleted student photos."

    def handle(self, *args, **options):
        failures = sum(
            not process_deletion(job)
            for job in PhotoDeletion.objects.order_by("pk").iterator()
        )
        if failures:
            raise CommandError(f"{failures} photo deletions remain queued.")
