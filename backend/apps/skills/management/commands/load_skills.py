from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.skills.catalog import CATALOG_PATH, CatalogError, load_catalog, read_catalog
from apps.skills.embeddings import refresh_skill_embeddings


class Command(BaseCommand):
    help = "Add or update skills from the curated list. Safe to repeat; never deletes skills."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the changes without saving them.")
        parser.add_argument("--skip-embeddings", action="store_true", help="Do not build missing embeddings.")
        parser.add_argument("--file", type=Path, default=CATALOG_PATH, help="Use another skill list.")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        try:
            result = load_catalog(read_catalog(options["file"]), dry_run=dry_run)
        except CatalogError as exc:
            raise CommandError(f"Nothing was saved.\n{exc}") from exc

        if options["verbosity"] >= 2:
            for name in result.created:
                self.stdout.write(f"+ {name}")
        for name in result.updated:
            self.stdout.write(f"~ {name}")
        prefix = "Dry run, nothing saved: " if dry_run else ""
        self.stdout.write(self.style.SUCCESS(
            f"{prefix}{len(result.created)} created, {len(result.updated)} updated, "
            f"{result.unchanged} unchanged."
        ))
        if dry_run or options["skip_embeddings"]:
            return
        try:
            built = refresh_skill_embeddings(only_missing=True)
        except Exception as exc:
            raise CommandError(
                f"The skills were saved, but their embeddings were not: {exc}\nRun embed_skills to retry."
            ) from exc
        self.stdout.write(self.style.SUCCESS(f"{built} skill embeddings built."))
