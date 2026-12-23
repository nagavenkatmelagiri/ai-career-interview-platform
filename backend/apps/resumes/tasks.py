import logging

from celery import shared_task

from apps.resumes.analysis import analyze_resume
from apps.resumes.services import process_resume

logger = logging.getLogger(__name__)


@shared_task(name="resumes.parse", ignore_result=True)
def parse_resume_task(resume_id: str) -> None:
    # Clients follow progress through Resume.status, not the Celery result.
    process_resume(resume_id)


@shared_task(name="resumes.analyze", ignore_result=True)
def analyze_resume_task(resume_id: str) -> None:
    # The resume stays COMPLETED on failure: its text was parsed and is still usable.
    # `manage.py analyze_resumes` retries resumes that are missing an embedding.
    try:
        analyze_resume(resume_id)
    except Exception:
        logger.exception("Analysis failed for resume %s", resume_id)
        raise
