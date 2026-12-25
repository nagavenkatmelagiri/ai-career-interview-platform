import logging

from celery import shared_task

from apps.interviews.work import check_answer, write_questions

logger = logging.getLogger(__name__)


# The model calls limit themselves; see work.py. These limits only catch a task that hangs.
_LIMITS = {"soft_time_limit": 420, "time_limit": 450}


# Clients follow progress through the interview, not the Celery result.
@shared_task(name="interviews.write_questions", ignore_result=True, **_LIMITS)
def write_questions_task(session_id: str, work_id: str) -> None:
    try:
        write_questions(session_id, work_id)
    except Exception:
        logger.exception("Writing questions failed for interview %s", session_id)
        raise


@shared_task(name="interviews.check_answer", ignore_result=True, **_LIMITS)
def check_answer_task(turn_id: str, work_id: str) -> None:
    try:
        check_answer(turn_id, work_id)
    except Exception:
        logger.exception("Checking answer %s failed", turn_id)
        raise
