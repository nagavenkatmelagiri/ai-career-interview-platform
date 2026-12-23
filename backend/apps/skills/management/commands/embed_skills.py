from django.core.management.base import BaseCommand

from apps.skills.embeddings import refresh_skill_embeddings


class Command(BaseCommand):
    help = "Build missing or outdated skill embeddings. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Count the changes without saving them.")

    def handle(self, *args, **options):
        count = refresh_skill_embeddings(dry_run=options["dry_run"])
        prefix = "Dry run, nothing saved: " if options["dry_run"] else ""
        self.stdout.write(self.style.SUCCESS(f"{prefix}{count} skill embeddings built."))
