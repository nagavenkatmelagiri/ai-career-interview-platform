from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.interviews.models import InterviewSession
from apps.jobs.models import JobDescription
from apps.matching.models import MatchAnalysis
from apps.resumes.models import Resume
from core.deletion import erase_job, erase_resume, remove_file

# A new upload is stored a moment before its database row.
MIN_FILE_AGE = timedelta(hours=1)


class Command(BaseCommand):
    help = "List data that was only hidden by earlier deletions, and files without a resume. Erases with --erase."

    def add_arguments(self, parser):
        parser.add_argument("--erase", action="store_true", help="Erase permanently. Without it, nothing changes.")

    def handle(self, *args, erase, **options):
        resumes = Resume.objects.filter(is_deleted=True)
        jobs = JobDescription.objects.filter(is_deleted=True)
        # The rest of a hidden resume or job is erased together with it.
        interviews = InterviewSession.objects.filter(is_deleted=True)
        matches = MatchAnalysis.objects.filter(is_deleted=True)
        files = list(self._files_without_resume())
        for name, count in (
            ("hidden resumes", resumes.count()), ("hidden jobs", jobs.count()),
            ("interviews of hidden resumes or jobs",
             (InterviewSession.objects.filter(resume__is_deleted=True)
              | InterviewSession.objects.filter(job_description__is_deleted=True)).distinct().count()),
            ("comparisons of hidden resumes or jobs",
             (MatchAnalysis.objects.filter(resume__is_deleted=True)
              | MatchAnalysis.objects.filter(job_description__is_deleted=True)).distinct().count()),
            ("hidden interviews", interviews.count()), ("hidden comparisons", matches.count()),
            ("files without a resume", len(files)),
        ):
            self.stdout.write(f"{count:6} {name}")
        if not erase:
            self.stdout.write("Nothing was changed. Run again with --erase to erase these permanently.")
            return
        for resume in resumes:
            erase_resume(resume)
        for job in jobs:
            erase_job(job)
        interviews.delete()
        matches.delete()
        kept = [path for path in files if not remove_file(path)]
        self.stdout.write("Erased." if not kept else f"Erased, but {len(kept)} files could not be removed.")

    def _files_without_resume(self):
        if not default_storage.exists("resumes"):
            return
        known = {path.replace("\\", "/") for path in Resume.objects.values_list("storage_url", flat=True)}
        for folder in default_storage.listdir("resumes")[0]:
            for name in default_storage.listdir(f"resumes/{folder}")[1]:
                path = f"resumes/{folder}/{name}"
                if path not in known and timezone.now() - default_storage.get_modified_time(path) > MIN_FILE_AGE:
                    yield path
