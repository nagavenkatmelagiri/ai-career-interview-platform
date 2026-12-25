"""Interviews through the API, with a scripted model."""
import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from kombu.exceptions import OperationalError
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from ai.embeddings.config import EMBEDDING_DIMENSION
from ai.llm.client import LLMError, LLMUnavailable
from apps.interviews import work
from apps.interviews.models import InterviewSession, InterviewTurn
from apps.interviews.services import difficulty_of
from apps.interviews.tasks import check_answer_task, write_questions_task
from apps.jobs.models import JobDescription, JobSkill
from apps.matching.models import MatchAnalysis
from apps.resumes.models import Resume, ResumeSkill
from apps.skills.models import Skill
from core.deletion import erase_job, erase_resume

pytestmark = pytest.mark.django_db
VECTOR = [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)
URL = "/api/v1/interviews/"
POINTS = ["Lists can be changed.", "Tuples cannot be changed.", "Tuples can be dictionary keys."]
GOOD = "Lists can be edited after creation, while tuples stay fixed forever."


class FakeModel:
    """Writes numbered questions, and credits the first `covered` points of any answer."""

    def __init__(self):
        self.prompts, self.covered, self.fail, self.written = [], 1, None, 0

    def generate_json(self, prompt, *, system, schema, temperature=0.0, seed=0):
        data = json.loads(prompt)
        self.prompts.append(data)
        if self.fail:
            raise self.fail
        if "topic" in data:
            self.written += 1
            words = ["alpha beta gamma delta", "one two three four", "red green blue pink", "sun moon star sky",
                     "cat dog cow hen", "oak elm fir ash", "tea milk juice water", "car bus tram bike"]
            return {"question": f"{words[self.written % 8]} {data['topic'].lower()}?", "expected_points": POINTS}
        if "pairs" in data:
            return {"pairs": [
                {"number": pair["number"], "says": "", "verdict": "states"} for pair in data["pairs"]]}
        quote = " ".join(data["answer"].split()[:5])
        if "expected_points" in data:
            return {"points": [{"number": number, "quote": quote, "covered": number <= self.covered}
                               for number in range(1, len(data["expected_points"]) + 1)]}
        parts = {name: {"quote": quote, "present": name == "situation"}
                 for name in ("situation", "task", "action", "result")}
        return {**parts, "tips": ["Name the tools that you used."]}


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(work, "get_llm", lambda: fake)
    monkeypatch.setattr(work, "_similarity", lambda texts, others: [0.9] * len(texts))
    return fake


@pytest.fixture(autouse=True)
def queue(monkeypatch):
    tasks = []
    for name, task in (("write", write_questions_task), ("check", check_answer_task)):
        monkeypatch.setattr(task, "delay", lambda *args, name=name: tasks.append((name, *args)))
    return tasks


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="owner")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def other_api():
    client = APIClient()
    client.force_authenticate(get_user_model().objects.create_user(username="other"))
    return client


@pytest.fixture
def pair(user):
    """A resume with Python and a kite project, and a job that wants Python, Docker and Teamwork."""
    resume = Resume.objects.create(
        user=user, file_name="cv.pdf", storage_url="x", file_size_bytes=1, mime_type="application/pdf",
        status="COMPLETED", embedding=VECTOR, parsed_json={
            "contact": {"name": "Asha Rao", "email": "asha@example.com"},
            "projects": [{"name": "Kite Shop", "technologies": ["React"], "links": ["https://kites.example.com"],
                          "description": ["Asha Rao built a shop, see https://kites.example.com or +91 98765 43210"]}],
        })
    job = JobDescription.objects.create(
        user=user, title="Developer", company="Kite Co", raw_text="Python", embedding=VECTOR,
        parsed_requirements={"skills": []})
    for name, category in (("Python", "PROGRAMMING_LANGUAGE"), ("Docker", "DEVOPS_TOOL"), ("Teamwork", "SOFT_SKILL")):
        skill = Skill.objects.create(name=name, canonical_name=name, category=category)
        JobSkill.objects.create(job_description=job, skill=skill)
        if name == "Python":
            ResumeSkill.objects.create(resume=resume, skill=skill, source_context="Asha Rao wrote Python daily")
    return resume, job


@pytest.fixture
def run(queue, django_capture_on_commit_callbacks):
    """Send a request, then do the queued work as a worker would."""
    def send(request, work_too=True):
        with django_capture_on_commit_callbacks(execute=True):
            response = request()
        while work_too and queue:
            name, pk, work_id = queue.pop(0)
            (work.write_questions if name == "write" else work.check_answer)(pk, work_id)
        return response
    return send


@pytest.fixture
def start(api, pair, run):
    def begin(work_too=True, **values):
        resume, job = pair
        return run(lambda: api.post(URL, {"resume_id": resume.pk, "job_id": job.pk, **values}), work_too)
    return begin


def path_of(response) -> str:
    return f"{URL}{response.json()['id']}/"


def answer(api, run, path, number, text=GOOD, work_too=True):
    return run(lambda: api.post(f"{path}questions/{number}/answer/", {"answer": text}), work_too)


# --- Starting ---------------------------------------------------------------------


def test_mixed_interview_from_start_to_report(api, start, run, model):
    response = start()
    assert response.status_code == 201, response.json()
    assert response.json()["status"] == "PREPARING" and response.json()["questions"] == []
    path = path_of(response)
    data = api.get(path).json()
    assert (data["status"], data["question_count"], data["answered_count"]) == ("IN_PROGRESS", 5, 0)
    assert len(data["questions"]) == 1  # Later questions stay hidden.
    assert data["report"] is None

    for number, covered in ((1, 3), (2, 1), (3, 0)):
        model.covered = covered
        answer(api, run, path, number)
    for number in (4, 5):
        answer(api, run, path, number, "In our club we lost the server last spring.")
    data = api.get(path).json()
    assert data["status"] == "COMPLETED"
    assert [item["kind"] for item in data["questions"]] == ["technical"] * 3 + ["behavioural"] * 2
    first = data["questions"][0]
    assert first["points"][0] == {"point": POINTS[0], "covered": True, "quote": "Lists can be edited after"}
    assert first["star"] is None and first["tips"] is None

    story = data["questions"][3]
    assert story["points"] is None and story["topic"] == "Teamwork"
    assert [part["part"] for part in story["star"] if part["quote"]] == ["situation"]
    assert "score" not in story

    report = data["report"]
    assert report["is_final"] and report["technical_score"] == data["technical_score"] == 44.44
    assert report["calculation"] == "3/3 + 1/3 + 0/3 = 4 of 9 expected points. 4 ÷ 9 × 100 = 44.44"
    assert report["strong_areas"] == ["Kite Shop"] and report["weak_areas"] == ["Python", "Docker"]
    assert report["missed_points"][0] == {"topic": "Python", "points": POINTS[1:]}
    assert {gap["skill"] for gap in report["skill_gaps"]} == {"Docker", "Teamwork"}
    turns = InterviewTurn.objects.order_by("turn_order")
    assert [turn.score is None for turn in turns] == [False] * 3 + [True] * 2
    session = InterviewSession.objects.get()
    assert session.communication_score is None and not turns.exclude(communication_score=None).exists()
    assert not MatchAnalysis.objects.exists()  # An interview does not add a comparison to the history.


def test_behavioural_interviews_need_no_model_to_start_and_have_no_score(api, start, run, model):
    model.fail = LLMUnavailable("off")
    path = path_of(start(interview_type="BEHAVIORAL", question_count=3))
    assert model.prompts == []
    model.fail = None
    for number in (1, 2, 3):
        answer(api, run, path, number)
    data = api.get(path).json()
    assert data["technical_score"] is None and data["report"]["technical_score"] is None
    assert data["report"]["calculation"] is None
    assert "not scored" in data["report"]["notes"][0]


def test_only_needed_facts_are_sent_to_the_model(start, api, run, model):
    path = path_of(start(interview_type="TECHNICAL"))
    answer(api, run, path, 1, "I am Asha Rao, write to asha@example.com. Lists can be edited.")
    sent = json.dumps(model.prompts)
    assert "Kite Shop" in sent and "wrote Python daily" in sent
    for private in ("Asha", "asha@", "kites.example.com", "98765"):
        assert private not in sent
    assert "asha@example.com" in api.get(path).json()["questions"][0]["answer"]  # The saved answer is untouched.


@pytest.mark.parametrize("values, status", [
    ({"question_count": 2}, 400), ({"question_count": 9}, 400), ({"interview_type": "SYSTEM_DESIGN"}, 400),
    ({"resume_id": "x"}, 400), ({"job_id": "8f9e6e0e-0000-4000-8000-000000000000"}, 404),
])
def test_bad_start_requests(start, queue, values, status):
    assert start(**values).status_code == status
    assert not InterviewSession.objects.exists() and queue == []


def test_resume_and_job_must_be_ready(start, pair):
    resume, job = pair
    Resume.objects.filter(pk=resume.pk).update(embedding=None)
    assert (start().status_code, start().json()["code"]) == (409, "resume_processing")
    Resume.objects.filter(pk=resume.pk).update(embedding=VECTOR)
    JobDescription.objects.filter(pk=job.pk).update(parsed_requirements=None)
    assert start().json()["code"] == "job_processing"


def test_nothing_technical_to_ask(start, pair, model):
    resume, job = pair
    JobSkill.objects.all().delete()
    resume.parsed_json["projects"] = []
    resume.save()
    assert start().json()["code"] == "no_technical_topics"
    assert start(interview_type="BEHAVIORAL").status_code == 201


def test_a_repeated_start_does_not_create_a_second_interview(start, queue):
    first, second = start(work_too=False), start(work_too=False)
    assert first.json()["id"] == second.json()["id"]
    assert len(queue) == 1
    assert start(work_too=False, question_count=3).json()["id"] != first.json()["id"]


def test_a_repeated_task_does_not_create_more_questions(start, queue, model):
    start(work_too=False)
    _, pk, work_id = queue.pop()
    work.write_questions(pk, work_id)
    work.write_questions(pk, work_id)
    assert InterviewTurn.objects.count() == 5
    assert model.written == 3


@pytest.mark.parametrize("title, years, level", [
    ("Senior Python Developer", 0, "SENIOR"), ("Developer Intern", 0, "INTERN"), ("Tech Lead", 2, "STAFF_LEAD"),
    ("Fresher Developer", 0, "JUNIOR"), ("Developer", 1, "JUNIOR"), ("Developer", 3, "MID_LEVEL"),
    ("Developer", 6, "SENIOR"), ("Developer", 0, "MID_LEVEL"), ("Internal Tools Developer", 3, "MID_LEVEL"),
])
def test_difficulty_comes_from_the_job(title, years, level):
    assert difficulty_of(JobDescription(title=title, min_years_experience=years)) == level


# --- Failures and retries -----------------------------------------------------------


@pytest.mark.parametrize("error, code", [
    (LLMUnavailable("http://secret:11434"), "model_unavailable"), (LLMError("secret reply"), "model_failed")])
def test_failed_question_writing_can_be_retried(api, start, run, model, error, code):
    model.fail = error
    path = path_of(start())
    data = api.get(path).json()
    assert data["status"] == "FAILED" and data["error"]["code"] == code
    assert "secret" not in json.dumps(data)
    model.fail = None
    assert run(lambda: api.post(path + "retry/")).json()["status"] == "PREPARING"
    assert api.get(path).json()["status"] == "IN_PROGRESS"
    assert run(lambda: api.post(path + "retry/")).status_code == 200  # Harmless when nothing failed.
    assert InterviewTurn.objects.count() == 5


def test_a_failed_check_keeps_the_answer_and_can_be_retried(api, start, run, model):
    path = path_of(start(interview_type="TECHNICAL", question_count=3))
    model.fail = LLMUnavailable("off")
    for number in (1, 2, 3):
        answer(api, run, path, number)
    data = api.get(path).json()
    question = data["questions"][0]
    assert (question["status"], question["answer"], question["points"]) == ("FAILED", GOOD, None)
    assert data["report"]["is_final"] is False and data["report"]["technical_score"] is None

    model.fail, model.covered = None, 2
    run(lambda: api.post(path + "questions/1/retry/"))
    data = api.get(path).json()
    assert data["questions"][0]["status"] == "CHECKED"
    assert data["report"]["technical_score"] == 66.67  # The two unchecked answers are left out.
    assert "left out of the score" in data["report"]["notes"][0]


def test_an_unexpected_error_is_raised_and_recorded(api, start, queue, model):
    path = path_of(start(work_too=False))
    model.fail = RuntimeError("secret")
    with pytest.raises(RuntimeError):
        work.write_questions(*queue.pop()[1:])
    assert api.get(path).json()["error"]["code"] == "internal_error"


def test_a_stopped_worker_leaves_something_that_can_be_retried(api, start, run, queue, model):
    path = path_of(start(work_too=False))
    old = queue.pop()
    InterviewSession.objects.update(updated_at=timezone.now() - timedelta(minutes=11))
    assert api.get(path).json()["error"]["code"] == "stalled"
    run(lambda: api.post(path + "retry/"), work_too=False)
    work.write_questions(*old[1:])  # The old task wakes up late and must not write anything.
    assert not InterviewTurn.objects.exists()
    work.write_questions(*queue.pop()[1:])
    assert InterviewTurn.objects.count() == 5


def test_an_unavailable_queue_is_reported(api, start, monkeypatch):
    def refuse(*args):
        raise OperationalError("redis://secret")

    monkeypatch.setattr(write_questions_task, "delay", refuse)
    data = api.get(path_of(start())).json()
    assert data["error"]["code"] == "queue_unavailable" and "secret" not in json.dumps(data)


# --- Answering ------------------------------------------------------------------------


def test_expected_points_are_hidden_until_the_answer_is_checked(api, start, run, queue, model):
    path = path_of(start(interview_type="TECHNICAL", question_count=3))
    before = api.get(path).content.decode()
    waiting = answer(api, run, path, 1, work_too=False).content.decode()
    assert "cannot be changed" not in before + waiting
    work.check_answer(*queue.pop()[1:])
    data = api.get(path).json()
    assert data["questions"][0]["points"] and data["questions"][1]["points"] is None

    api.post(path + "finish/")  # Unanswered questions keep their points to themselves.
    data = api.get(path).json()
    assert [item["status"] for item in data["questions"]] == ["CHECKED", "NOT_ANSWERED", "NOT_ANSWERED"]
    assert data["questions"][1]["points"] is None
    assert [item["topic"] for item in data["report"]["missed_points"]] == ["Kite Shop"]


def test_finishing_early_counts_unanswered_technical_questions_as_missed(api, start, run, model):
    path = path_of(start())
    model.covered = 3
    answer(api, run, path, 1)
    report = api.post(path + "finish/").json()["report"]
    assert report["technical_score"] == 33.33
    assert report["calculation"].startswith("3/3 + 0/3 + 0/3 = 3 of 9")
    assert report["notes"] == ["Technical questions you did not answer: 2. Their expected points count as missed."]
    assert api.post(path + "finish/").status_code == 200
    assert answer(api, run, path, 2).json()["code"] == "interview_finished"


def test_finishing_without_answers_is_not_a_zero(api, start, model):
    path = path_of(start())
    report = api.post(path + "finish/").json()["report"]
    assert report["technical_score"] is None and "there is no score" in report["notes"][0]


def test_a_finished_interview_is_scored_when_the_last_check_arrives(api, start, run, queue, model):
    path = path_of(start(interview_type="TECHNICAL", question_count=3))
    answer(api, run, path, 1, work_too=False)
    data = api.post(path + "finish/").json()
    assert data["technical_score"] is None and data["report"]["is_final"] is False
    work.check_answer(*queue.pop()[1:])
    data = api.get(path).json()
    assert data["technical_score"] == 11.11 and data["report"]["is_final"] is True


def test_an_answer_sent_twice_is_checked_once(api, start, run, queue, model):
    path = path_of(start())
    assert answer(api, run, path, 1, work_too=False).status_code == 200
    assert answer(api, run, path, 1, work_too=False).status_code == 200
    assert len(queue) == 1
    changed = answer(api, run, path, 1, "Something else entirely", work_too=False)
    assert (changed.status_code, changed.json()["code"]) == (409, "already_answered")
    task = queue.pop()
    work.check_answer(*task[1:])
    model.covered = 3
    work.check_answer(*task[1:])  # The same task delivered again.
    assert float(InterviewTurn.objects.get(turn_order=1).score) == 33.33


@pytest.mark.parametrize("text, code", [("", "empty_answer"), (" \n ?!", "empty_answer"), ("a" * 3001, "too_long")])
def test_unusable_answers(api, start, run, model, text, code):
    path = path_of(start())
    response = answer(api, run, path, 1, text)
    assert (response.status_code, response.json()["code"]) == (400, code)
    assert api.get(path).json()["answered_count"] == 0


def test_questions_are_answered_in_order(api, start, run, model):
    path = path_of(start())
    assert answer(api, run, path, 2).json()["code"] == "not_current"
    assert answer(api, run, path, 9).status_code == 404


def test_answers_need_questions(api, start):
    path = path_of(start(work_too=False))
    assert api.post(path + "finish/").json()["code"] == "not_ready"
    assert api.post(path + "questions/1/answer/", {"answer": GOOD}).status_code == 404


# --- Access, deletion and limits ----------------------------------------------------------


def test_another_users_interviews_do_not_exist(api, other_api, start, run, pair, model):
    path = path_of(start())
    for action in ("", ):
        assert other_api.get(path + action).status_code == 404
    for action in ("retry/", "finish/", "questions/1/retry/"):
        assert other_api.post(path + action).status_code == 404
    assert other_api.post(path + "questions/1/answer/", {"answer": GOOD}).status_code == 404
    assert other_api.get(URL).json()["count"] == 0
    resume, job = pair
    assert other_api.post(URL, {"resume_id": resume.pk, "job_id": job.pk}).status_code == 404
    assert api.get(path).json()["status"] == "IN_PROGRESS"


@pytest.mark.parametrize("index", [0, 1])
def test_deleting_the_resume_or_job_erases_its_interviews(api, start, queue, pair, model, index):
    path = path_of(start(work_too=False))
    [erase_resume, erase_job][index](pair[index])
    assert api.get(path).status_code == 404
    assert api.get(URL).json()["count"] == 0
    work.write_questions(*queue.pop()[1:])  # Work that was waiting stops too.
    assert model.prompts == [] and not InterviewTurn.objects.exists()


def test_the_list_is_newest_first_and_uses_few_queries(api, start, run, model):
    paths = [path_of(start(interview_type="BEHAVIORAL")) for _ in range(3)]
    answer(api, run, paths[0], 1)
    with CaptureQueriesContext(connection, ) as queries:
        rows = api.get(URL).json()["results"]
    assert [f"{URL}{row['id']}/" for row in rows] == paths[::-1]
    assert rows[2]["answered_count"] == 1 and rows[0]["job_title"] == "Developer"
    assert "questions" not in rows[0]
    assert len(queries) == 2


@pytest.mark.parametrize("scope", ["interview_start", "interview_answer"])
def test_rate_limits(api, start, run, model, monkeypatch, scope):
    path = path_of(start())
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {
        "interview_start": "100/hour", "interview_answer": "100/hour", scope: "1/hour"})
    if scope == "interview_start":
        response = api.post(path + "retry/")
    else:
        answer(api, run, path, 1)
        response = api.post(path + "questions/1/retry/")
    assert response.status_code == 429 and response["Retry-After"]
