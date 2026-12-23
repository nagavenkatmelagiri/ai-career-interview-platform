import logging

from django.core.management.base import BaseCommand, CommandError

from apps.jobs.models import JobDescription
from apps.jobs.services import JobStatus, analyze_job, job_status

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Analyze jobs that are pending or failed. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="List the jobs without changing them.")

    def handle(self, *args, **options):
        jobs = JobDescription.objects.filter(is_deleted=False).only("parsed_requirements").order_by("created_at")
        ids = [job.pk for job in jobs if job_status(job) is not JobStatus.COMPLETED]
        if options["dry_run"]:
            for job_id in ids:
                self.stdout.write(str(job_id))
            self.stdout.write(f"Dry run, nothing saved: {len(ids)} jobs to analyze.")
            return

        failed = 0
        for job_id in ids:
            try:
                analyze_job(job_id)
            except Exception:  # One bad job must not stop the rest.
                failed += 1
                logger.exception("Analysis failed for job %s", job_id)
        if failed:
            raise CommandError(f"{len(ids) - failed} jobs analyzed, {failed} failed. See the log.")
        self.stdout.write(self.style.SUCCESS(f"{len(ids)} jobs analyzed."))
