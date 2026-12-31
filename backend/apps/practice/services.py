"""Practice tests: a fixed list of questions, marked here and never by an AI model."""
import json
import random
from pathlib import Path

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.practice.models import PracticeQuestion, PracticeTest

QUESTIONS_PATH = Path(__file__).parent / "data" / "questions.json"
QUESTIONS_PER_TEST = 10
OPTION_COUNT = 4


class PracticeError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


@transaction.atomic
def start_test(user, area: str) -> tuple[PracticeTest, bool]:
    """Start a test, or return the unfinished one of this area. Also says whether it is new."""
    # The lock makes a double click wait, so that it finds the first test instead of adding a second.
    get_user_model().objects.select_for_update().get(pk=user.pk)
    unfinished = PracticeTest.objects.filter(user=user, area=area, submitted_at=None).first()
    if unfinished:
        return unfinished, False
    questions = list(PracticeQuestion.objects.filter(area=area, is_active=True).order_by("?")[:QUESTIONS_PER_TEST])
    if len(questions) < QUESTIONS_PER_TEST:
        raise PracticeError("not_enough_questions", "There are not enough questions in this area yet.")
    return PracticeTest.objects.create(user=user, area=area, questions=[_copy(q) for q in questions]), True


def _copy(question: PracticeQuestion) -> dict:
    # A new order each time, so that nobody can learn the position of an answer.
    order = random.sample(range(len(question.options)), len(question.options))
    return {
        "topic": question.topic, "text": question.text, "explanation": question.explanation,
        "options": [question.options[position] for position in order],
        "correct": order.index(question.correct),
    }


@transaction.atomic
def submit_test(user, test_id, answers: list[int | None]) -> PracticeTest:
    """Mark a test. This happens once, and an empty answer counts as wrong."""
    test = PracticeTest.objects.select_for_update().get(pk=test_id, user=user)
    if test.submitted_at:
        raise PracticeError("already_submitted", "This test was already submitted.")
    if len(answers) != len(test.questions):
        raise PracticeError("wrong_answer_count", f"Send {len(test.questions)} answers, with null for an empty one.")
    test.answers = answers
    test.score = sum(answer == question["correct"] for answer, question in zip(answers, test.questions))
    test.submitted_at = timezone.now()
    test.save(update_fields=["answers", "score", "submitted_at", "updated_at"])
    return test


def load_questions() -> int:
    """Add the starter questions that are missing. Existing ones stay as the administrator left them."""
    known = set(PracticeQuestion.objects.exclude(code=None).values_list("code", flat=True))
    new = [
        PracticeQuestion(
            code=item["code"], area=item["area"], topic=item["topic"], text=item["text"], options=item["options"],
            correct=item["options"].index(item["answer"]), explanation=item["explanation"])
        for item in json.loads(QUESTIONS_PATH.read_text(encoding="utf-8")) if item["code"] not in known
    ]
    PracticeQuestion.objects.bulk_create(new, ignore_conflicts=True)
    return len(new)
