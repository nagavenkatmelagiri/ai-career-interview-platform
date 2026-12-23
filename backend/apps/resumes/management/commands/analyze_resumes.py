import logging

from django.core.management.base import BaseCommand, CommandError

from apps.resumes.analysis import analyze_resume
from apps.resumes.models import ParsingStatus, Resume

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Find skills and build embeddings for parsed resumes that have none. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="List the resumes without changing them.")
        parser.add_argument("--all", action="store_true", help="Include resumes that were already analyzed.")

    def handle(self, *args, **options):
        resumes = Resume.objects.filter(status=ParsingStatus.COMPLETED, is_deleted=False)
        if not options["all"]:
            resumes = resumes.filter(embedding__isnull=True)
        ids = list(resumes.order_by("created_at").values_list("pk", flat=True))
        if options["dry_run"]:
            for resume_id in ids:
                self.stdout.write(str(resume_id))
            self.stdout.write(f"Dry run, nothing saved: {len(ids)} resumes to analyze.")
            return

        failed = 0
        for resume_id in ids:
            try:
                analyze_resume(resume_id)
            except Exception:  # One bad resume must not stop the rest.
                failed += 1
                logger.exception("Analysis failed for resume %s", resume_id)
        if failed:
            raise CommandError(f"{len(ids) - failed} resumes analyzed, {failed} failed. See the log.")
        self.stdout.write(self.style.SUCCESS(f"{len(ids)} resumes analyzed."))
