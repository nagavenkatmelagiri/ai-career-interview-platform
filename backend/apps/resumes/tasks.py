from celery import shared_task

from apps.resumes.services import process_resume


@shared_task(name="resumes.parse", ignore_result=True)
def parse_resume_task(resume_id: str) -> None:
    # Clients follow progress through Resume.status, not the Celery result.
    process_resume(resume_id)
