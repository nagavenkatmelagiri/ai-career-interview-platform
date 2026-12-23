"""The report of a finished interview, worked out from its saved questions."""
from ai.interviews.scoring import Tally, total
from apps.interviews.models import InterviewSession, InterviewTurn
from apps.interviews.state import QuestionState, is_technical, question_state, tally


def technical_total(turns: list[InterviewTurn]) -> Tally:
    """Points of all technical questions. Unanswered ones count as missed, once one is answered.

    An answer whose check is not finished is left out until it is.
    """
    technical = [turn for turn in turns if is_technical(turn)]
    if not any(turn.candidate_transcript is not None and tally(turn) for turn in technical):
        return Tally(0, 0)
    return total([points for turn in technical if (points := tally(turn))])


def build_report(session: InterviewSession, turns: list[InterviewTurn]) -> dict:
    states = {turn.pk: question_state(session, turn) for turn in turns}
    waiting = [turn for turn in turns if states[turn.pk] is QuestionState.CHECKING]
    failed = [turn for turn in turns if states[turn.pk] is QuestionState.FAILED]
    unanswered = [turn for turn in turns if states[turn.pk] is QuestionState.NOT_ANSWERED]
    technical = [turn for turn in turns if is_technical(turn)]
    points = technical_total(turns)
    counted = [turn for turn in technical if points.expected and tally(turn)]
    answered = [turn for turn in counted if turn.candidate_transcript is not None]

    missed = [
        {"topic": turn.target_competency,
         "points": [item["point"] for item in turn.feedback_json["points"] if not item["covered"]]}
        for turn in answered
    ]
    return {
        "is_final": not waiting and not failed,
        "technical_score": points.score,
        "calculation": _calculation(counted, points),
        "notes": _notes(technical, answered, unanswered, waiting, failed),
        "strong_areas": _names(turn for turn in answered if tally(turn).is_strong),
        "weak_areas": _names(turn for turn in answered if not tally(turn).is_strong),
        "missed_points": [item for item in missed if item["points"]],
        "skill_gaps": session.detailed_report["skill_gaps"],
    }


def _names(turns) -> list[str]:
    return list(dict.fromkeys(turn.target_competency for turn in turns))


def _calculation(counted: list[InterviewTurn], points: Tally) -> str | None:
    if points.score is None:
        return None
    parts = " + ".join(f"{tally(turn).covered}/{tally(turn).expected}" for turn in counted)
    return f"{parts} = {points.covered} of {points.expected} expected points. " \
           f"{points.covered} ÷ {points.expected} × 100 = {points.score}"


def _notes(technical, answered, unanswered, waiting, failed) -> list[str]:
    notes = []
    if not technical:
        notes.append("Behavioural answers are not scored, so this interview has no score.")
    elif not answered and not waiting and not failed:
        notes.append("No technical question was answered, so there is no score.")
    skipped = sum(is_technical(turn) for turn in unanswered)
    if skipped and answered:
        notes.append(
            f"Technical questions you did not answer: {skipped}. Their expected points count as missed.")
    if waiting:
        notes.append(f"Answers still being checked: {len(waiting)}. The report will change when they are done.")
    if failed:
        notes.append(f"Answers that could not be checked: {len(failed)}. They are left out of the score.")
    return notes
