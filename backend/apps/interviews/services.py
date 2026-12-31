"""Interview practice: start, answer, finish. The slow model calls are in work.py."""
import logging
import random
import re

from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError

from ai.interviews.text import remove_contact_details
from ai.interviews.topics import Topic, TopicKind, choose_behavioural, choose_technical
from ai.parsing.clean import clean_text
from apps.interviews.models import InterviewSession, InterviewStatus, InterviewTurn, InterviewType, JobQuestion
from apps.interviews.state import (
    InterviewState, QuestionState, interview_state, new_work, question_state, tally)
from apps.jobs.models import InterviewDifficulty, JobDescription
from apps.jobs.services import shared_jobs
from apps.matching.services import MatchError, compare, lock_ready_pair
from apps.resumes.models import Resume
from apps.skills.models import SkillCategory

logger = logging.getLogger(__name__)

MIN_QUESTIONS, MAX_QUESTIONS, DEFAULT_QUESTIONS = 3, 8, 5
MAX_JOB_QUESTIONS = 20
MAX_ANSWER_CHARS = 3_000  # About 500 words. Also keeps prompts inside the model's context.
TYPES = (InterviewType.TECHNICAL, InterviewType.BEHAVIORAL, InterviewType.MIXED)
_QUEUE_DOWN = {"code": "queue_unavailable", "message": "Processing is unavailable. Please try again later."}


class InterviewError(Exception):
    """An action that is not possible. `message` is safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def own_interviews(user):
    """The user's interviews. Like match reports, they are hidden once the resume or job is deleted."""
    if user is None or user.pk is None:
        return InterviewSession.objects.none()
    return InterviewSession.objects.filter(
        user=user, is_deleted=False, resume__is_deleted=False, job_description__is_deleted=False)


def start_interview(
    user, resume_id, job_id, interview_type: str = InterviewType.MIXED, question_count: int = DEFAULT_QUESTIONS
) -> tuple[InterviewSession, bool]:
    """Create an interview and queue its questions. Returns (interview, created).

    Sending the same request again while the questions are being written returns the same interview.
    """
    if interview_type not in TYPES:
        raise InterviewError("bad_type", "Choose a technical, behavioural or mixed interview.")
    if not MIN_QUESTIONS <= question_count <= MAX_QUESTIONS:
        raise InterviewError("bad_count", f"Choose from {MIN_QUESTIONS} to {MAX_QUESTIONS} questions.")
    with transaction.atomic():
        try:
            resume, job = lock_ready_pair(user, resume_id, job_id)
        except MatchError as exc:
            raise InterviewError(exc.code, exc.message) from exc
        for earlier in own_interviews(user).filter(
            resume=resume, job_description=job, interview_type=interview_type,
            status=InterviewStatus.SCHEDULED, is_deleted=False,
        ):
            if (interview_state(earlier) is InterviewState.PREPARING
                    and _planned_count(earlier) == question_count):
                return earlier, False

        report = compare(resume, job)
        plan = _plan(resume, job, report, interview_type, question_count)
        gaps = sorted(
            report["related_skills"] + report["missing_skills"], key=lambda gap: not gap["is_required"])
        session = InterviewSession.objects.create(
            user=user, resume=resume, job_description=job, interview_type=interview_type,
            difficulty=difficulty_of(job),
            detailed_report={
                "schema_version": 1,
                "plan": plan,
                "skill_gaps": [{"skill": gap["skill"], "is_required": gap["is_required"]} for gap in gaps],
                "work": new_work(),
            })
        _enqueue_questions(session)
    return session, True


def _planned_count(session: InterviewSession) -> int:
    plan = session.detailed_report["plan"]
    return len(plan["technical"]) + len(plan["behavioural"])


def _plan(resume: Resume, job: JobDescription, report: dict, interview_type: str, count: int) -> dict:
    """Choose the topics now, so the model only has to word the questions.

    The administrator's questions for the job take the places first. The plan copies them, so a later
    change does not affect this interview.
    """
    technical = {
        InterviewType.TECHNICAL: count, InterviewType.BEHAVIORAL: 0,
        InterviewType.MIXED: (count * 3 + 4) // 5,  # 3 of 5, rounded up.
    }[interview_type]
    rng = random.Random()
    own_technical = _own_questions(job, InterviewType.TECHNICAL, technical, rng)
    own_behavioural = _own_questions(job, InterviewType.BEHAVIORAL, count - technical, rng)
    topics = _technical_topics(resume, report)
    if technical > len(own_technical) and not topics:
        raise InterviewError(
            "no_technical_topics",
            "No technical skills or projects were found to ask about. Choose a behavioural interview instead.")
    wanted = report["matched_skills"] + report["related_skills"] + report["missing_skills"]
    names = [name for item in wanted for name in item["options"]]
    soft = [item["skill"] for item in wanted if item["category"] == SkillCategory.SOFT_SKILL]
    return {
        "technical": own_technical + [
            {"kind": topic.kind.value, "name": topic.name, "facts": list(topic.facts)}
            for topic in choose_technical(topics, technical - len(own_technical), rng)
        ],
        "behavioural": own_behavioural + [
            {"name": name, "question": question}
            for name, question in choose_behavioural(
                soft, count - technical - len(own_behavioural), rng,
                covered=frozenset(item["name"].lower() for item in own_behavioural))
        ],
        "known_names": sorted(set(names)),
    }


def _own_questions(job: JobDescription, kind: str, count: int, rng: random.Random) -> list[dict]:
    """Up to `count` questions that an administrator wrote. With too many, each interview gets a random choice."""
    questions = list(job.interview_questions.filter(kind=kind).order_by("created_at", "pk"))
    if len(questions) > count:
        questions = rng.sample(questions, count)
    return [{"own": True, "name": item.topic, "question": item.text, "points": item.points} for item in questions]


def _technical_topics(resume: Resume, report: dict) -> list[Topic]:
    parsed = resume.parsed_json or {}
    person = (parsed.get("contact") or {}).get("name")

    def clean(text: str) -> str:
        return remove_contact_details(text, person)[:300]

    topics = []
    for project in parsed.get("projects", []):
        facts = [", ".join(project.get("technologies", [])), *project.get("description", [])[:6]]
        facts = tuple(clean(fact) for fact in facts if fact)
        if facts and project.get("name"):
            topics.append(Topic(TopicKind.PROJECT, clean(project["name"]), facts))
    for item in report["matched_skills"]:
        if item["category"] != SkillCategory.SOFT_SKILL:
            facts = (clean(item["resume_source"]),) if item["resume_source"] else ()
            topics.append(Topic(TopicKind.SKILL, item["met_by"][0], facts))
    for item in report["related_skills"] + report["missing_skills"]:
        if item["category"] != SkillCategory.SOFT_SKILL:
            facts = (clean(item["job_source"]),) if item["job_source"] else ()
            topics.append(Topic(TopicKind.GAP, item["options"][0], facts))
    return topics


def difficulty_of(job: JobDescription) -> str:
    """Use the level in the job title, then the years it asks for, then the job's own level."""
    title = job.title.lower()
    for level, pattern in (
        (InterviewDifficulty.INTERN, r"\b(intern|internship|trainee)\b"),
        (InterviewDifficulty.STAFF_LEAD, r"\b(lead|staff|principal|architect)\b"),
        (InterviewDifficulty.SENIOR, r"\b(senior|sr)\b"),
        (InterviewDifficulty.JUNIOR, r"\b(junior|jr|fresher|graduate|entry[ -]level)\b"),
    ):
        if re.search(pattern, title):
            return level
    years = job.min_years_experience
    if not years:
        return job.seniority_level
    if years < 2:
        return InterviewDifficulty.JUNIOR
    return InterviewDifficulty.MID_LEVEL if years < 5 else InterviewDifficulty.SENIOR


def add_job_question(job_id, **values) -> JobQuestion:
    """Add an administrator's question to a shared job. Raises JobDescription.DoesNotExist."""
    with transaction.atomic():
        job = shared_jobs().select_for_update().get(pk=job_id)  # The lock keeps the count right.
        if job.interview_questions.count() >= MAX_JOB_QUESTIONS:
            raise InterviewError("too_many_questions", f"A job can have {MAX_JOB_QUESTIONS} interview questions.")
        return JobQuestion.objects.create(job_description=job, **values)


def retry_questions(user, interview_id) -> InterviewSession:
    with transaction.atomic():
        session = _lock(user, interview_id)
        if interview_state(session) is InterviewState.FAILED:
            session.detailed_report["work"] = new_work()
            session.save(update_fields=["detailed_report", "updated_at"])
            _enqueue_questions(session)
    return session  # Anything else is already under way or done, so a repeated request is harmless.


def submit_answer(user, interview_id, number: int, answer: str) -> InterviewSession:
    """Save an answer, then queue its check. Answers cannot be changed afterwards."""
    if len(answer) > MAX_ANSWER_CHARS:
        raise InterviewError("too_long", f"The answer is longer than {MAX_ANSWER_CHARS:,} characters.")
    answer = clean_text(answer)
    if not any(character.isalnum() for character in answer):
        raise InterviewError("empty_answer", "Write an answer first.")
    if len(answer) > MAX_ANSWER_CHARS:  # Cleaning can expand some characters.
        raise InterviewError("too_long", f"The answer is longer than {MAX_ANSWER_CHARS:,} characters.")
    with transaction.atomic():
        session = _lock(user, interview_id)
        turn = _find_turn(session, number)
        if turn.candidate_transcript is not None:
            if turn.candidate_transcript == answer:
                return session  # The same request sent twice.
            raise InterviewError("already_answered", "This question has already been answered.")
        if session.status != InterviewStatus.IN_PROGRESS:
            raise InterviewError("interview_finished", "This interview is finished.")
        if session.turns.filter(turn_order__lt=number, candidate_transcript=None).exists():
            raise InterviewError("not_current", "Answer the earlier question first.")
        turn.candidate_transcript = answer
        turn.feedback_json = {"work": new_work()}
        turn.save(update_fields=["candidate_transcript", "feedback_json", "updated_at"])
        if not session.turns.filter(candidate_transcript=None).exists():
            _complete(session)
        _enqueue_check(turn)
    return session


def retry_check(user, interview_id, number: int) -> InterviewSession:
    """Check a saved answer again after a failure."""
    with transaction.atomic():
        session = _lock(user, interview_id)
        turn = _find_turn(session, number)
        if question_state(session, turn) is QuestionState.FAILED:
            turn.feedback_json = {"work": new_work()}
            turn.save(update_fields=["feedback_json", "updated_at"])
            _enqueue_check(turn)
    return session


def finish_interview(user, interview_id) -> InterviewSession:
    with transaction.atomic():
        session = _lock(user, interview_id)
        if session.status == InterviewStatus.SCHEDULED:
            raise InterviewError("not_ready", "The questions are not ready yet.")
        if session.status == InterviewStatus.IN_PROGRESS:
            _complete(session)
    return session


def _complete(session: InterviewSession) -> None:
    session.status = InterviewStatus.COMPLETED
    session.completed_at = timezone.now()
    session.save(update_fields=["status", "completed_at", "updated_at"])
    save_score(session)


def save_score(session: InterviewSession) -> None:
    """Store the technical score of a finished interview. Only technical questions have points."""
    from apps.interviews.report import technical_total

    turns = list(session.turns.all())
    if session.status != InterviewStatus.COMPLETED:
        return
    session.technical_score = session.overall_score = technical_total(turns).score
    session.save(update_fields=["technical_score", "overall_score", "updated_at"])


def turn_score(turn: InterviewTurn):
    points = tally(turn)
    return points.score if points else None


def _lock(user, interview_id) -> InterviewSession:
    session = own_interviews(user).select_for_update(of=("self",)).filter(pk=interview_id).first()
    if session is None:
        raise InterviewError("not_found", "The interview was not found.")
    return session


def _find_turn(session: InterviewSession, number: int) -> InterviewTurn:
    turn = session.turns.filter(turn_order=number).first()
    if turn is None:
        raise InterviewError("not_found", "The question was not found.")
    return turn


def _enqueue_questions(session: InterviewSession) -> None:
    from apps.interviews.tasks import write_questions_task

    _enqueue(write_questions_task, session)


def _enqueue_check(turn: InterviewTurn) -> None:
    from apps.interviews.tasks import check_answer_task

    _enqueue(check_answer_task, turn)


def _enqueue(task, row) -> None:
    holder = row.detailed_report if isinstance(row, InterviewSession) else row.feedback_json
    work_id = holder["work"]["id"]

    def send():
        from apps.interviews.work import record_failure

        try:
            task.delay(str(row.pk), work_id)
        except OperationalError:
            logger.exception("Could not queue work for %s %s", type(row).__name__, row.pk)
            record_failure(type(row), row.pk, work_id, _QUEUE_DOWN)

    transaction.on_commit(send)
