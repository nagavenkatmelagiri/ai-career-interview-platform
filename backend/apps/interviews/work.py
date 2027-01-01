"""The model calls of an interview, run by Celery.

Each function gets the id of the attempt it belongs to. It saves only if that attempt is still
the current one and unfinished, so repeated or late tasks change nothing.
"""
import logging
import time

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ai.embeddings.encoder import embed_texts
from ai.interviews.answers import check_points, check_story
from ai.interviews.questions import write_question
from ai.interviews.text import remove_contact_details
from ai.interviews.topics import Topic, TopicKind
from ai.llm.client import LLMError, LLMUnavailable, OllamaClient
from apps.interviews.limits import CALL_SECONDS, WRITING_SECONDS
from apps.interviews.models import InterviewSession, InterviewStatus, InterviewTurn
from apps.interviews.services import save_score, turn_score
from apps.interviews.state import is_checked, is_technical

logger = logging.getLogger(__name__)

_UNAVAILABLE = {
    "code": "model_unavailable",
    "message": "The local AI model did not answer. Check that Ollama is running, then try again."}
_BAD_REPLY = {
    "code": "model_failed", "message": "The AI model did not give a usable reply. Please try again."}
_INTERNAL = {"code": "internal_error", "message": "Something went wrong. Please try again."}


def get_llm() -> OllamaClient:
    return OllamaClient(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL, timeout=CALL_SECONDS)


def write_questions(session_id, work_id: str) -> None:
    session = InterviewSession.objects.filter(
        pk=session_id, is_deleted=False, resume__is_deleted=False, job_description__is_deleted=False).first()
    if session is None or not _is_current(session, work_id):
        return
    _mark_started(session)
    plan = session.detailed_report["plan"]
    with _failures_recorded(session, work_id):
        turns = []
        for kind in ("technical", "behavioural"):  # The administrator's own questions come first, word for word.
            for item in plan[kind]:
                if item.get("own"):
                    rubric = {"kind": kind, "points": item["points"]} if kind == "technical" else {"kind": kind}
                    turns.append(_turn(session, len(turns) + 1, item["name"], item["question"], rubric))
        asked = [turn.question_text for turn in turns]
        llm = get_llm()
        deadline = time.monotonic() + WRITING_SECONDS
        for item in plan["technical"]:
            if item.get("own"):
                continue
            topic = Topic(TopicKind(item["kind"]), item["name"], tuple(item["facts"]))
            question = write_question(
                llm, topic, session.get_difficulty_display(), " ".join(plan["known_names"]), asked, deadline)
            asked.append(question.text)
            turns.append(_turn(session, len(turns) + 1, item["name"], question.text, {
                "kind": "technical", "topic_kind": item["kind"], "points": list(question.points)}))
        for item in plan["behavioural"]:
            if not item.get("own"):
                turns.append(_turn(
                    session, len(turns) + 1, item["name"], item["question"], {"kind": "behavioural"}))
        with transaction.atomic():
            session = InterviewSession.objects.select_for_update().filter(pk=session_id).first()
            if session is not None and _is_current(session, work_id):
                InterviewTurn.objects.bulk_create(turns)
                session.status = InterviewStatus.IN_PROGRESS
                session.total_turns = len(turns)
                session.save(update_fields=["status", "total_turns", "updated_at"])


def _turn(session, number: int, topic: str, question: str, rubric: dict) -> InterviewTurn:
    return InterviewTurn(
        session=session, turn_order=number, target_competency=topic[:150], question_text=question,
        expected_rubric=rubric)


def check_answer(turn_id, work_id: str) -> None:
    turn = InterviewTurn.objects.filter(
        pk=turn_id, session__is_deleted=False, session__resume__is_deleted=False,
        session__job_description__is_deleted=False,
    ).select_related("session__resume").first()
    if turn is None or not _is_current(turn, work_id):
        return
    _mark_started(turn)
    person = ((turn.session.resume.parsed_json or {}).get("contact") or {}).get("name")
    answer = remove_contact_details(turn.candidate_transcript, person)
    with _failures_recorded(turn, work_id):
        star = {}
        if is_technical(turn):
            results = check_points(
                get_llm(), _similarity, turn.question_text, turn.expected_rubric["points"], answer)
            feedback = {"points": [
                {"point": item.point, "covered": item.covered, "quote": item.quote} for item in results]}
        else:
            story = check_story(get_llm(), turn.question_text, answer)
            star, feedback = story.quotes, {"tips": list(story.tips)}
        with transaction.atomic():
            # Same order as submit_answer(): the interview first, so the two cannot block each other.
            session = InterviewSession.objects.select_for_update().filter(pk=turn.session_id).first()
            turn = InterviewTurn.objects.select_for_update().filter(pk=turn_id).first()
            if session is not None and turn is not None and _is_current(turn, work_id):
                turn.star_breakdown = star
                turn.feedback_json = {**turn.feedback_json, **feedback}
                turn.score = turn_score(turn)
                turn.save(update_fields=["star_breakdown", "feedback_json", "score", "updated_at"])
                save_score(session)


def _similarity(texts, others) -> list[float]:
    vectors = embed_texts([*texts, *others])
    half = len(texts)
    return [sum(a * b for a, b in zip(*pair, strict=True)) for pair in zip(vectors[:half], vectors[half:], strict=True)]


def _is_current(row, work_id: str) -> bool:
    if isinstance(row, InterviewSession):
        work, finished = row.detailed_report.get("work", {}), row.status != InterviewStatus.SCHEDULED
    else:
        work, finished = row.feedback_json.get("work", {}), is_checked(row)
    return work.get("id") == work_id and not work.get("error") and not finished


def _mark_started(row) -> None:
    """Count the time from now, so that waiting behind other interviews does not make the work look stalled."""
    type(row).objects.filter(pk=row.pk).update(updated_at=timezone.now())


class _failures_recorded:
    """Save why the work failed, in words that are safe to show. The log has the details."""

    def __init__(self, row, work_id: str):
        self.row, self.work_id = row, work_id

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback) -> bool:
        if error is None or not isinstance(error, Exception):
            return False
        expected = isinstance(error, LLMError)
        problem = (
            _UNAVAILABLE if isinstance(error, LLMUnavailable) else _BAD_REPLY if expected else _INTERNAL)
        record_failure(type(self.row), self.row.pk, self.work_id, problem)
        if expected:
            logger.warning("%s %s: %s", type(self.row).__name__, self.row.pk, type(error).__name__)
        return expected  # A bug is raised again, so that it is noticed.


def record_failure(model, pk, work_id: str, problem: dict) -> None:
    with transaction.atomic():
        row = model.objects.select_for_update().filter(pk=pk).first()
        if row is not None and _is_current(row, work_id):
            name = "detailed_report" if model is InterviewSession else "feedback_json"
            getattr(row, name)["work"]["error"] = problem
            row.save(update_fields=[name, "updated_at"])
