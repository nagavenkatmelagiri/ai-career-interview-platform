import logging
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError

from ai.parsing.errors import ResumeParseError
from ai.parsing.extract import MAX_FILE_BYTES, PDF_MIME, detect_mime_type
from ai.parsing.isolated import parse_resume_isolated
from apps.resumes.models import ParsingStatus, Resume
from core.api import stalled_error
from core.deletion import remove_file

logger = logging.getLogger(__name__)

# Where parsed_json keeps the reason why skills could not be found. The parsed text next to it is still usable.
ANALYSIS_ERROR = "analysis_error"
# Problems that may be gone the next time. The others are caused by the file itself.
_WORTH_RETRYING = {"queue_unavailable", "internal_error", "analysis_failed", "stalled"}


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


def resume_error(resume: Resume, is_analyzed: bool) -> dict | None:
    """Why processing failed at any step, as a `code` and `message` that are safe to show, or None.

    The caller passes `is_analyzed`, because the views do not load the embedding.
    """
    parsed = resume.parsed_json or {}
    if resume.status == ParsingStatus.FAILED:
        return parsed.get("error")
    if resume.status == ParsingStatus.COMPLETED:
        if is_analyzed:
            return None
        if ANALYSIS_ERROR in parsed:
            return parsed[ANALYSIS_ERROR]
    return stalled_error(resume.updated_at, "Processing stopped before it was finished. Please try again.")


def can_retry(error: dict | None) -> bool:
    return error is not None and error["code"] in _WORTH_RETRYING


def retry_resume(resume_id) -> None:
    """Queue the step that failed again. Does nothing if the resume is ready or still being processed.

    Raises ResumeParseError if the file itself is the problem.
    """
    with transaction.atomic():
        # The lock makes a repeated request wait, and then find nothing left to retry.
        resume = Resume.objects.select_for_update().filter(pk=resume_id, is_deleted=False).first()
        if resume is None:
            return
        error = resume_error(resume, resume.embedding is not None)
        if error is None:
            return
        if not can_retry(error):
            raise ResumeParseError("cannot_retry", "Trying again will not help with this file. Upload a different one.")
        if resume.status == ParsingStatus.COMPLETED:
            parsed = {key: value for key, value in (resume.parsed_json or {}).items() if key != ANALYSIS_ERROR}
            _update(resume_id, parsed_json=parsed)
            transaction.on_commit(lambda: _enqueue_analysis(resume_id))
        else:
            _update(resume_id, status=ParsingStatus.PENDING, parsed_json=None)
            transaction.on_commit(lambda: _enqueue(resume_id))


def process_resume(resume_id) -> None:
    """Parse a stored resume and save the result. Safe to run more than once, and after a deletion."""
    resume = Resume.objects.filter(pk=resume_id).first()
    if resume is None or resume.is_deleted or resume.status == ParsingStatus.COMPLETED:
        return
    _update(resume_id, status=ParsingStatus.PROCESSING)

    try:
        with default_storage.open(resume.storage_url) as stored:
            data = stored.read()
        parsed = parse_resume_isolated(data)
        saved = _update(
            resume_id, raw_text=parsed.text, parsed_json=parsed.data, status=ParsingStatus.COMPLETED)
    except ResumeParseError as exc:
        saved = _mark_failed(resume_id, exc.code, exc.message)
    except Exception:
        if _mark_failed(resume_id, "internal_error", "Something went wrong while reading the resume."):
            raise
        saved = False  # Deleted meanwhile, so the file may be gone too.
    else:
        if saved:
            transaction.on_commit(lambda: _enqueue_analysis(resume_id))
    if not saved:
        remove_file(resume.storage_url)  # The deletion may not have been able to while it was being read.


def _enqueue_analysis(resume_id) -> None:
    from apps.resumes.tasks import analyze_resume_task

    try:
        analyze_resume_task.delay(str(resume_id))
    except OperationalError:
        logger.exception("Could not queue analysis of resume %s", resume_id)
        record_analysis_error(
            resume_id, "queue_unavailable", "Your resume was read, but its skills could not be found yet. Please try again later.")


def record_analysis_error(resume_id, code: str, message: str) -> None:
    """Save why analysis failed. The status stays COMPLETED, because the text was read and is still usable."""
    with transaction.atomic():
        # A resume that already has an embedding is ready, even if a repeated run failed.
        resume = Resume.objects.select_for_update().filter(
            pk=resume_id, status=ParsingStatus.COMPLETED, embedding__isnull=True).first()
        if resume is not None:
            _update(resume_id, parsed_json={
                **(resume.parsed_json or {}), ANALYSIS_ERROR: {"code": code, "message": message}})


def _mark_failed(resume_id, code: str, message: str) -> bool:
    """Save why parsing failed. Returns False if the resume was deleted.

    After a retry two runs can overlap, so a result that the other one saved is kept.
    """
    Resume.objects.filter(pk=resume_id).exclude(status=ParsingStatus.COMPLETED).update(
        status=ParsingStatus.FAILED, parsed_json={"error": {"code": code, "message": message}},
        updated_at=timezone.now())
    return Resume.objects.filter(pk=resume_id).exists()


def _update(resume_id, **values) -> bool:
    """Change a resume if it still exists. Never brings back a deleted one."""
    return bool(Resume.objects.filter(pk=resume_id).update(**values, updated_at=timezone.now()))
