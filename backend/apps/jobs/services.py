import logging
from enum import Enum

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from kombu.exceptions import OperationalError

from ai.embeddings.documents import embed_document
from ai.jobs.requirements import JobRequirements, Need, read_requirements
from ai.parsing.clean import clean_text
from apps.interviews.models import InterviewSession
from apps.jobs.models import JobDescription, JobSkill, JobVisibility
from apps.matching.models import MatchAnalysis
from apps.skills.matching import build_matcher
from core.api import stalled_error
from core.deletion import erase_job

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


def shared_jobs():
    """The jobs that administrators manage, open or closed. Never a user's private jobs."""
    return JobDescription.objects.filter(
        visibility__in=(JobVisibility.OPEN, JobVisibility.CLOSED), is_deleted=False)


def readable_jobs(user):
    """The jobs a user may open: open ones, private ones they once added, and closed ones they have used.

    The reports of a closed job still link to it.
    """
    if user is None or user.pk is None:  # filter(user=None) would find jobs that have no owner.
        return JobDescription.objects.none()
    used = (
        Q(pk__in=MatchAnalysis.objects.filter(user=user, is_deleted=False).values("job_description"))
        | Q(pk__in=InterviewSession.objects.filter(user=user, is_deleted=False).values("job_description")))
    return JobDescription.objects.filter(
        Q(visibility=JobVisibility.OPEN) | Q(visibility=JobVisibility.PRIVATE, user=user)
        | (Q(visibility=JobVisibility.CLOSED) & used), is_deleted=False)


def listed_jobs(user):
    """The jobs a user can choose from. A shared job appears once its analysis is complete."""
    unfinished = Q(parsed_requirements__isnull=True) | Q(parsed_requirements={}) | Q(
        parsed_requirements__has_key="error")
    return readable_jobs(user).exclude(visibility=JobVisibility.CLOSED).exclude(
        Q(visibility=JobVisibility.OPEN) & unfinished)


def create_job(
    user, title: str, text: str, company: str = "", location: str = "",
    visibility: str = JobVisibility.PRIVATE,
) -> JobDescription:
    """Save pasted job text and queue it for analysis. Raises JobError if it is not usable."""
    if user is None or user.pk is None:
        raise JobError("no_owner", "A job must belong to a user.")
    values = _clean(title, text, company, location)
    with transaction.atomic():
        job = JobDescription.objects.create(user=user, visibility=visibility, **values)
        transaction.on_commit(lambda: _enqueue(job.pk))
    return job


def update_shared_job(job_id, is_open: bool | None = None, **changes) -> JobDescription:
    """Change a shared job. Reads it again if its title or text changed, or if the last try did not finish.

    `changes` may hold title, text, company and location. Saved reports and interviews stay as they are.
    """
    with transaction.atomic():
        job = shared_jobs().select_for_update().get(pk=job_id)
        before = (job.title, job.raw_text)
        if changes:  # Opening and closing always works.
            current = {
                "title": job.title, "text": job.raw_text, "company": job.company or "",
                "location": job.location or ""}
            for name, value in _clean(**{**current, **changes}).items():
                setattr(job, name, value)
        unfinished = job_status(job) is JobStatus.FAILED or (
            job_status(job) is JobStatus.PENDING and stalled_error(job.updated_at) is not None)
        if is_open is not None:
            job.visibility = JobVisibility.OPEN if is_open else JobVisibility.CLOSED
        if unfinished or (job.title, job.raw_text) != before:
            job.job_skills.all().delete()
            job.parsed_requirements = job.embedding = None
            job.min_years_experience = 0
            transaction.on_commit(lambda: _enqueue(job.pk))
        job.save()
    return job


def delete_shared_job(job_id) -> None:
    """Erase a shared job that nobody has used. Other people's reports must not vanish, so a used job is closed."""
    with transaction.atomic():
        # Comparing and starting an interview lock the job too, so neither can begin in between.
        job = shared_jobs().select_for_update().get(pk=job_id)
        if job.matches.exists() or job.interview_sessions.exists() or job.applications.exists():
            raise JobError(
                "job_in_use", "People have already used this job, so it cannot be deleted. Close it instead.")
        erase_job(job)


def _clean(title: str, text: str, company: str, location: str) -> dict:
    """The checked column values. Raises JobError if they are not usable."""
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
    return {"title": title, "raw_text": text, "company": company or None, "location": location or None}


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
        _mark_failed(
            job_id, "internal_error", "Something went wrong while reading the job description.",
            title=job.title, raw_text=job.raw_text)  # Not if it was edited meanwhile: that has its own task.
        raise


@transaction.atomic
def _save(job: JobDescription, requirements: JobRequirements, embedding) -> None:
    if not JobDescription.objects.select_for_update().filter(
            pk=job.pk, title=job.title, raw_text=job.raw_text).exists():
        return  # Deleted or edited while it was being read. An edit has its own task.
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


def _mark_failed(job_id, code: str, message: str, **unchanged) -> None:
    JobDescription.objects.filter(pk=job_id, **unchanged).update(
        parsed_requirements={"error": {"code": code, "message": message}}, updated_at=timezone.now())
