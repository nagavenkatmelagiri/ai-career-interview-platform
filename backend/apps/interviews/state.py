"""What the stored rows mean. Progress is derived, because the tables have no columns for it.

InterviewSession.detailed_report holds what is known when the interview starts, plus
  "work": {"id", "error"}   the current attempt at writing the questions
InterviewTurn.feedback_json holds
  "work": {"id", "error"}   the current attempt at checking the answer
  "points" or "tips"        the result; its presence means the check is finished
"""
import uuid
from datetime import timedelta

from django.db import models
from django.utils import timezone

from ai.interviews.scoring import Tally
from apps.interviews.models import InterviewSession, InterviewStatus, InterviewTurn

# Longer than any task may take. After this the worker must have stopped, so allow a retry.
STALE_AFTER = timedelta(minutes=10)
_STALLED = {"code": "stalled", "message": "This is taking too long. Please try again."}


class InterviewState(models.TextChoices):
    PREPARING = "PREPARING"
    FAILED = "FAILED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class QuestionState(models.TextChoices):
    OPEN = "OPEN"
    CHECKING = "CHECKING"
    CHECKED = "CHECKED"
    FAILED = "FAILED"
    NOT_ANSWERED = "NOT_ANSWERED"


def new_work() -> dict:
    """Mark the start of an attempt. A task may only save while its id is still the current one."""
    return {"id": str(uuid.uuid4()), "error": None}


def work_error(work: dict, changed_at) -> dict | None:
    if work.get("error"):
        return work["error"]
    return _STALLED if timezone.now() - changed_at > STALE_AFTER else None


def interview_error(session: InterviewSession) -> dict | None:
    if session.status != InterviewStatus.SCHEDULED:
        return None
    return work_error(session.detailed_report.get("work", {}), session.updated_at)


def interview_state(session: InterviewSession) -> InterviewState:
    if session.status == InterviewStatus.COMPLETED:
        return InterviewState.COMPLETED
    if session.status == InterviewStatus.IN_PROGRESS:
        return InterviewState.IN_PROGRESS
    return InterviewState.FAILED if interview_error(session) else InterviewState.PREPARING


def is_technical(turn: InterviewTurn) -> bool:
    return turn.expected_rubric["kind"] == "technical"


def is_checked(turn: InterviewTurn) -> bool:
    return "points" in turn.feedback_json or "tips" in turn.feedback_json


def question_error(turn: InterviewTurn) -> dict | None:
    if turn.candidate_transcript is None or is_checked(turn):
        return None
    return work_error(turn.feedback_json.get("work", {}), turn.updated_at)


def question_state(session: InterviewSession, turn: InterviewTurn) -> QuestionState:
    if turn.candidate_transcript is None:
        return (
            QuestionState.NOT_ANSWERED if session.status == InterviewStatus.COMPLETED else QuestionState.OPEN)
    if is_checked(turn):
        return QuestionState.CHECKED
    return QuestionState.FAILED if question_error(turn) else QuestionState.CHECKING


def tally(turn: InterviewTurn) -> Tally | None:
    """Points of one technical question, or None when it cannot be counted (yet)."""
    if not is_technical(turn):
        return None
    if turn.candidate_transcript is None:
        return Tally(0, len(turn.expected_rubric["points"]))
    if not is_checked(turn):
        return None
    points = turn.feedback_json["points"]
    return Tally(sum(point["covered"] for point in points), len(points))
