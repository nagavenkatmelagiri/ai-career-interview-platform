import logging

from celery import shared_task

from apps.jobs.services import analyze_job

logger = logging.getLogger(__name__)


@shared_task(name="jobs.analyze", ignore_result=True)
def analyze_job_task(job_id: str) -> None:
    # Clients follow progress through job_status(), not the Celery result.
    try:
        analyze_job(job_id)
    except Exception:
        logger.exception("Analysis failed for job %s", job_id)
        raise
