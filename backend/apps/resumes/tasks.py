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
    # analyze_resume() saves the reason of a failure for the user, who can then retry.
    # `manage.py analyze_resumes` retries every resume that is missing an embedding.
    try:
        analyze_resume(resume_id)
    except Exception:
        logger.exception("Analysis failed for resume %s", resume_id)
        raise
