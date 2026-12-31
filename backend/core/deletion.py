"""Permanent deletion. Rows go in one transaction; files are removed only after it succeeds."""
import logging

from django.core.files.storage import default_storage
from django.db import transaction

logger = logging.getLogger(__name__)


def remove_file(path: str) -> bool:
    """Remove a stored file. A missing file is fine. `erase_leftovers` finds files that could not be removed."""
    try:
        default_storage.delete(path)
        return True
    except OSError as exc:  # For example, a worker is still reading it on Windows.
        logger.error("Could not remove the stored file %s: %s", path, type(exc).__name__)
        return False


def erase_resume(resume) -> None:
    """Erase a resume with its file, skills, comparisons, interviews and applications."""
    with transaction.atomic():
        resume = type(resume).objects.select_for_update().filter(pk=resume.pk).first()
        if resume is None:
            return  # Deleted by another request a moment ago.
        resume.interview_sessions.all().delete()  # These would only lose their link otherwise.
        path = resume.storage_url
        resume.delete()
        transaction.on_commit(lambda: remove_file(path))


def erase_job(job) -> None:
    """Erase a job with its requirements, comparisons and interviews. The shared skill list is not touched."""
    with transaction.atomic():
        job = type(job).objects.select_for_update().filter(pk=job.pk).first()
        if job is None:
            return
        job.interview_sessions.all().delete()
        job.delete()


def erase_account(user) -> None:
    """Erase a person with everything they own."""
    with transaction.atomic():
        user = type(user).objects.select_for_update().filter(pk=user.pk).first()
        if user is None:
            return
        for resume in user.resumes.all():
            erase_resume(resume)
        # Private jobs would otherwise stay behind without an owner. Shared jobs do stay: other people use them.
        for job in user.job_descriptions.filter(visibility="PRIVATE"):
            erase_job(job)
        folder = f"resumes/{user.pk}"
        user.delete()
        transaction.on_commit(lambda: _remove_empty_folder(folder))


def _remove_empty_folder(folder: str) -> None:
    if default_storage.exists(folder):
        remove_file(folder)  # Refused, and logged, if a file could not be removed.
