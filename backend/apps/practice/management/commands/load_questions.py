from django.core.management.base import BaseCommand

from apps.practice.services import load_questions


class Command(BaseCommand):
    help = "Add the starter questions of the practice tests. Safe to repeat; never changes or deletes a question."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"{load_questions()} questions added."))
