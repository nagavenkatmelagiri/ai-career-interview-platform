"""Interviews wait for the slow AI model, so they must not hold up other work or run out of time."""
import runpy
from datetime import timedelta
from pathlib import Path

import pytest
from django.utils import timezone

from ai.interviews import answers
from apps.interviews import limits, work
from apps.interviews.models import InterviewSession
from config.celery import app
from tests.test_interviews import api, model, pair, path_of, queue, run, start, user  # noqa: F401


@pytest.mark.parametrize(("task", "waits_with_interviews"), [
    ("interviews.write_questions", True),
    ("interviews.check_answer", True),
    ("resumes.analyze", False),
    ("jobs.analyze", False),
])
def test_interviews_have_their_own_queue(settings, task, waits_with_interviews):
    app.loader.import_default_modules()
    assert task in app.tasks
    expected = settings.INTERVIEW_QUEUE if waits_with_interviews else settings.CELERY_TASK_DEFAULT_QUEUE
    assert app.amqp.router.route({}, task)["queue"].name == expected


def test_a_worker_without_a_chosen_queue_takes_all_work(settings):
    # Not app.amqp.queues, which also remembers queues that other tests have used.
    assert {queue.name for queue in app.conf.task_queues} == {settings.CELERY_TASK_DEFAULT_QUEUE, settings.INTERVIEW_QUEUE}


def test_production_has_a_worker_for_each_queue():
    compose = (Path(__file__).resolve().parents[2] / "docker-compose.production.yml").read_text(encoding="utf-8")
    assert compose.count('"-Q", "celery",') == compose.count('"-Q", "celery-interviews",') == 1


@pytest.mark.parametrize("reply_seconds", [15, 60, 240])
def test_the_limits_leave_time_for_every_reply(settings, reply_seconds):
    settings.OLLAMA_TIMEOUT = reply_seconds
    values = runpy.run_path(limits.__file__)
    # Checking an answer: two readings and a second look, each asked again after a bad reply.
    longest = max(3 * answers.ATTEMPTS * reply_seconds, values["WRITING_SECONDS"] + reply_seconds)
    assert longest < values["TASK_SOFT_SECONDS"] < values["TASK_SECONDS"] < values["STALE_AFTER"].total_seconds()


@pytest.mark.django_db
def test_time_in_the_queue_does_not_count_against_the_work(start, api, queue, model, monkeypatch):  # noqa: F811
    """An interview that waited eight minutes behind others gets its full time once it begins."""
    path = path_of(start(work_too=False))
    InterviewSession.objects.update(updated_at=timezone.now() - timedelta(minutes=8))
    seen = []

    def slow_reply(*args, **kwargs):
        InterviewSession.objects.update(updated_at=InterviewSession.objects.get().updated_at - timedelta(minutes=5))
        seen.append(api.get(path).json()["status"])
        InterviewSession.objects.update(updated_at=timezone.now())
        return original(*args, **kwargs)

    original = model.generate_json
    monkeypatch.setattr(model, "generate_json", slow_reply)
    _, pk, work_id = queue.pop(0)
    work.write_questions(pk, work_id)

    assert seen and set(seen) == {"PREPARING"}
    assert api.get(path).json()["status"] == "IN_PROGRESS"
