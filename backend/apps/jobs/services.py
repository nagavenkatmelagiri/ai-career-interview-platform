import logging
from enum import Enum

from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError

from ai.embeddings.documents import embed_document
from ai.jobs.requirements import JobRequirements, Need, read_requirements
from ai.parsing.clean import clean_text
from apps.jobs.models import JobDescription, JobSkill
from apps.skills.matching import build_matcher

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2  # 2 added "alternatives"
MIN_LETTERS = 50
MAX_CHARS = 20_000  # About ten pages. Also bounds the work on Windows, where Celery time limits do nothing.


class JobError(Exception):
    """A job that cannot be accepted. `message` is safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class JobStatus(Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


def job_status(job: JobDescription) -> JobStatus:
    """Progress is derived from parsed_requirements, because jobs have no status column."""
    if not job.parsed_requirements:
        return JobStatus.PENDING
    return JobStatus.FAILED if "error" in job.parsed_requirements else JobStatus.COMPLETED


def create_job(user, title: str, text: str, company: str = "", location: str = "") -> JobDescription:
    """Save pasted job text and queue it for analysis. Raises JobError if it is not usable."""
    if user is None or user.pk is None:
        raise JobError("no_owner", "A job must belong to a user.")
    if len(text) > MAX_CHARS:
        raise JobError("too_long", f"The job description is longer than {MAX_CHARS:,} characters.")
    title, company, location = (" ".join(clean_text(value).split()) for value in (title, company, location))
    text = clean_text(text)
    if not title:
        raise JobError("no_title", "Enter a job title.")
    if sum(ch.isalpha() for ch in text) < MIN_LETTERS:
        raise JobError("too_short", "The job description is too short to analyze.")
    if len(text) > MAX_CHARS:  # Cleaning can expand some characters.
        raise JobError("too_long", f"The job description is longer than {MAX_CHARS:,} characters.")
    for name, value in (("title", title), ("company", company), ("location", location)):
        if len(value) > JobDescription._meta.get_field(name).max_length:
            raise JobError(f"{name}_too_long", f"The {name} is too long.")

    with transaction.atomic():
        job = JobDescription.objects.create(
            user=user, title=title, raw_text=text, company=company or None, location=location or None)
        transaction.on_commit(lambda: _enqueue(job.pk))
    return job


def _enqueue(job_id) -> None:
    from apps.jobs.tasks import analyze_job_task

    try:
        analyze_job_task.delay(str(job_id))
    except OperationalError:
        logger.exception("Could not queue job %s", job_id)
        _mark_failed(job_id, "queue_unavailable", "Processing is unavailable. Please try again later.")


def analyze_job(job_id) -> None:
    """Read a job's requirements and save them. Safe to run more than once.

    A completed job is left alone, and JobSkill rows and minimum years that a person
    already entered are kept. A failed job is tried again.
    """
    job = JobDescription.objects.filter(pk=job_id).first()
    if job is None or job.is_deleted or job_status(job) is JobStatus.COMPLETED:
        return
    try:
        # The title often names the main skill: "Senior Python Developer".
        requirements = read_requirements(f"{job.title}\n{job.raw_text[:MAX_CHARS]}", build_matcher())
        embedding = embed_document(requirements.relevant_text)
        _save(job, requirements, embedding)
    except Exception:
        _mark_failed(job_id, "internal_error", "Something went wrong while reading the job description.")
        raise


@transaction.atomic
def _save(job: JobDescription, requirements: JobRequirements, embedding) -> None:
    if not JobDescription.objects.select_for_update().filter(pk=job.pk).exists():
        return  # Deleted while it was being read.
    JobSkill.objects.bulk_create(
        [
            JobSkill(
                job_description=job,
                skill_id=skill.key,
                is_required=skill.need is not Need.PREFERRED,
                minimum_years=skill.minimum_years or 0,
            )
            for skill in requirements.skills
        ],
        ignore_conflicts=True,  # Keeps rows a person added, edited or removed.
    )
    JobDescription.objects.filter(pk=job.pk, min_years_experience=0).update(
        min_years_experience=requirements.minimum_years or 0)
    job.parsed_requirements = _to_json(requirements)
    job.embedding = embedding
    job.save(update_fields=["parsed_requirements", "embedding", "updated_at"])


def _to_json(requirements: JobRequirements) -> dict:
    years = requirements.minimum_years
    return {
        "schema_version": SCHEMA_VERSION,
        "minimum_years": None if years is None else float(years),
        "minimum_years_source": requirements.minimum_years_source,
        "skills": [
            {
                "skill_id": skill.key,
                "text": skill.text,
                "source": skill.source,
                "is_required": skill.need is not Need.PREFERRED,
                "assumed": skill.need is Need.ASSUMED,
                "minimum_years": None if skill.minimum_years is None else float(skill.minimum_years),
            }
            for skill in requirements.skills
        ],
        # Each entry is one requirement that any of its skills meets.
        "alternatives": [
            {
                "skill_ids": list(group.keys),
                "source": group.source,
                "is_required": group.need is not Need.PREFERRED,
                "assumed": group.need is Need.ASSUMED,
            }
            for group in requirements.alternatives
        ],
        "warnings": [] if requirements.skills else ["no_skills_found"],
    }


def _mark_failed(job_id, code: str, message: str) -> None:
    JobDescription.objects.filter(pk=job_id).update(
        parsed_requirements={"error": {"code": code, "message": message}}, updated_at=timezone.now())
