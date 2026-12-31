"""The interview questions that administrators write for a job."""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from ai.interviews.topics import BEHAVIOURAL
from ai.llm.client import LLMUnavailable
from apps.interviews.models import InterviewTurn, JobQuestion
from apps.interviews.services import MAX_JOB_QUESTIONS
from apps.jobs.models import JobDescription, JobSkill
from tests.test_interviews import (  # noqa: F401  Fixtures are found by name.
    answer, api, model, pair, path_of, queue, run, start, user)

pytestmark = pytest.mark.django_db
TECHNICAL = {
    "kind": "TECHNICAL", "topic": "Kites", "text": "Why does a kite need a tail?",
    "points": ["A tail adds drag.", "A tail keeps the kite steady."]}
STORY = {"kind": "BEHAVIORAL", "topic": "Teamwork", "text": "Tell me about a kite you built with others."}


@pytest.fixture
def job(pair):  # noqa: F811
    job = pair[1]
    job.visibility = "OPEN"
    job.save()
    return job


@pytest.fixture
def boss():
    client = APIClient()
    client.force_authenticate(get_user_model().objects.create_user(username="boss", is_staff=True))
    return client


@pytest.fixture
def url(job):
    return f"/api/v1/admin/jobs/{job.pk}/interview-questions/"


def add(job, count, **values):
    return [JobQuestion.objects.create(
        job_description=job, **{**TECHNICAL, "text": f"Kite question number {number}?", **values}) for number in range(count)]


def asked(kind=None):
    turns = InterviewTurn.objects.order_by("turn_order")
    return [turn.question_text for turn in turns if kind in (None, turn.expected_rubric["kind"])]


def test_an_administrator_adds_changes_and_deletes_questions(boss, url):
    created = boss.post(url, TECHNICAL, format="json")
    assert created.status_code == 201, created.json()
    story = boss.post(url, {**STORY, "points": ["Ignored for a story."]}, format="json").json()
    assert story["points"] == []
    assert [item["topic"] for item in boss.get(url).json()["results"]] == ["Kites", "Teamwork"]

    one = f"/api/v1/admin/interview-questions/{created.json()['id']}/"
    assert boss.patch(one, {"topic": "Wind"}, format="json").json()["points"] == TECHNICAL["points"]
    assert boss.patch(one, {"kind": "BEHAVIORAL"}, format="json").json()["points"] == []
    assert boss.patch(one, {"kind": "TECHNICAL"}, format="json").status_code == 400  # Its points are gone.
    assert boss.delete(one).status_code == 204
    assert boss.get(one).status_code == 404


@pytest.mark.parametrize("change", [
    {"points": []}, {"points": ["Only one."]}, {"points": ["Same.", "Same."]}, {"points": ["1", "2", "3", "4", "5", "6"]},
    {"points": ["x" * 201, "y"]}, {"points": [" ", "y"]}, {"kind": "MIXED"}, {"text": " "}, {"text": "x" * 501},
    {"topic": ""}, {"topic": "x" * 61}])
def test_wrong_questions_are_refused(boss, url, change):
    response = boss.post(url, {**TECHNICAL, **change}, format="json")
    assert response.status_code == 400 and set(response.json()) == set(change)
    assert not JobQuestion.objects.exists()


def test_a_job_has_a_limited_number_of_questions(boss, url, job):
    add(job, MAX_JOB_QUESTIONS)
    response = boss.post(url, TECHNICAL, format="json")
    assert (response.status_code, response.json()["code"]) == (409, "too_many_questions")
    assert len(boss.get(url).json()["results"]) == MAX_JOB_QUESTIONS  # One page holds them all.


def test_only_administrators_reach_the_questions_and_only_for_shared_jobs(api, boss, url, job):  # noqa: F811
    one = f"/api/v1/admin/interview-questions/{add(job, 1)[0].pk}/"
    assert [api.get(url).status_code, api.post(url, TECHNICAL, format="json").status_code] == [403, 403]
    assert [getattr(api, method)(one).status_code for method in ("get", "patch", "delete")] == [403] * 3
    assert "Kite question" not in str(api.get(f"/api/v1/jobs/{job.pk}/").json())
    JobDescription.objects.update(visibility="PRIVATE")
    assert [boss.get(url).status_code, boss.post(url, TECHNICAL, format="json").status_code] == [404, 404]


def test_the_questions_are_asked_first_and_the_model_writes_the_rest(api, start, run, model, job):  # noqa: F811
    add(job, 1, text=TECHNICAL["text"])
    JobQuestion.objects.create(job_description=job, **STORY)
    path = path_of(start())
    assert asked()[:2] == [TECHNICAL["text"], STORY["text"]]
    assert (len(asked("technical")), len(asked("behavioural")), model.written) == (3, 2, 2)
    assert all(TECHNICAL["text"] in prompt["already_asked"] for prompt in model.prompts)
    assert BEHAVIOURAL["Teamwork"] not in asked()  # That topic is already covered.

    question = api.get(path).json()["questions"][0]
    assert question["points"] is None  # Hidden until the answer is checked.
    model.covered = 1
    answer(api, run, path, 1, "The tail adds some drag to it.")
    points = api.get(path).json()["questions"][0]["points"]
    assert [(item["point"], item["covered"]) for item in points] == [
        (TECHNICAL["points"][0], True), (TECHNICAL["points"][1], False)]


def test_more_questions_than_places_are_a_random_choice_without_the_model(start, model, job):  # noqa: F811
    add(job, 10)
    model.fail = LLMUnavailable("off")
    start(interview_type="TECHNICAL", question_count=4)
    assert len(set(asked())) == 4 and all(text.startswith("Kite question") for text in asked())
    assert model.prompts == []


def test_only_questions_of_the_chosen_type_are_asked(start, model, job):  # noqa: F811
    add(job, 2)
    start(interview_type="BEHAVIORAL", question_count=3)
    assert set(asked()) <= set(BEHAVIOURAL.values()) and len(asked()) == 3


def test_own_questions_are_enough_when_nothing_else_can_be_asked(start, pair, model, job):  # noqa: F811
    add(job, 3)
    JobSkill.objects.all().delete()
    pair[0].parsed_json["projects"] = []
    pair[0].save()
    assert start(interview_type="TECHNICAL", question_count=3).status_code == 201
    assert start(interview_type="TECHNICAL", question_count=4).json()["code"] == "no_technical_topics"


def test_a_started_interview_keeps_its_questions(api, boss, start, queue, job):  # noqa: F811
    from apps.interviews import work

    add(job, 3)
    start(work_too=False, interview_type="TECHNICAL", question_count=3)
    JobQuestion.objects.all().delete()
    work.write_questions(*queue.pop()[1:])
    assert len(asked()) == 3 and all(text.startswith("Kite question") for text in asked())


def test_an_unused_job_is_deleted_with_its_questions(boss, url, job):
    add(job, 2)
    assert boss.delete(f"/api/v1/admin/jobs/{job.pk}/").status_code == 204
    assert not JobQuestion.objects.exists()
