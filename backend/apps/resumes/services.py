import logging
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from kombu.exceptions import OperationalError

from ai.parsing.errors import ResumeParseError
from ai.parsing.extract import MAX_FILE_BYTES, PDF_MIME, detect_mime_type
from ai.parsing.parser import parse_resume
from apps.resumes.models import ParsingStatus, Resume

logger = logging.getLogger(__name__)


def create_resume(user, uploaded_file) -> Resume:
    """Store an uploaded file and queue it for parsing.

    Raises ResumeParseError if the file type or size is not accepted.
    """
    # One extra byte is enough to detect an oversized file without reading it all.
    data = uploaded_file.read(MAX_FILE_BYTES + 1)
    mime_type = detect_mime_type(data)
    extension = "pdf" if mime_type == PDF_MIME else "docx"
    # The stored name never contains the user's file name.
    path = default_storage.save(f"resumes/{user.pk}/{uuid.uuid4()}.{extension}", ContentFile(data))
    try:
        with transaction.atomic():
            resume = Resume.objects.create(
                user=user,
                file_name=uploaded_file.name[-255:],
                storage_url=path,
                file_size_bytes=len(data),
                mime_type=mime_type,
            )
    except Exception:
        default_storage.delete(path)
        raise
    transaction.on_commit(lambda: _enqueue(resume.pk))
    return resume


def _enqueue(resume_id) -> None:
    from apps.resumes.tasks import parse_resume_task

    try:
        parse_resume_task.delay(str(resume_id))
    except OperationalError:
        logger.exception("Could not queue resume %s", resume_id)
        _mark_failed(resume_id, "queue_unavailable", "Processing is unavailable. Please try again later.")


def process_resume(resume_id) -> None:
    """Parse a stored resume and save the result. Safe to run more than once."""
    resume = Resume.objects.get(pk=resume_id)
    if resume.is_deleted or resume.status == ParsingStatus.COMPLETED:
        return
    resume.status = ParsingStatus.PROCESSING
    resume.save(update_fields=["status", "updated_at"])

    try:
        with default_storage.open(resume.storage_url) as stored:
            parsed = parse_resume(stored.read())
        resume.raw_text = parsed.text
        resume.parsed_json = parsed.data
        resume.status = ParsingStatus.COMPLETED
        resume.save(update_fields=["raw_text", "parsed_json", "status", "updated_at"])
    except ResumeParseError as exc:
        _mark_failed(resume_id, exc.code, exc.message)
    except Exception:
        _mark_failed(resume_id, "internal_error", "Something went wrong while reading the resume.")
        raise
    else:
        transaction.on_commit(lambda: _enqueue_analysis(resume_id))


def _enqueue_analysis(resume_id) -> None:
    from apps.resumes.tasks import analyze_resume_task

    try:
        analyze_resume_task.delay(str(resume_id))
    except OperationalError:
        # Parsing succeeded, so the status stays COMPLETED. `manage.py analyze_resumes` catches up.
        logger.exception("Could not queue analysis of resume %s", resume_id)


def _mark_failed(resume_id, code: str, message: str) -> None:
    resume = Resume.objects.get(pk=resume_id)
    resume.status = ParsingStatus.FAILED
    resume.parsed_json = {"error": {"code": code, "message": message}}
    resume.save(update_fields=["status", "parsed_json", "updated_at"])
