import os
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection

from ai.parsing.parser import parse_resume
from apps.jobs.services import JobStatus, create_job, job_status
from apps.jobs.tasks import analyze_job_task
from apps.matching.services import match_resume_to_job
from apps.resumes import services
from apps.resumes.analysis import analyze_resume
from apps.resumes.models import ParsingStatus, Resume
from apps.resumes.search import search_resumes
from apps.resumes.tasks import parse_resume_task
from apps.skills.catalog import load_catalog, read_catalog
from apps.skills.embeddings import refresh_skill_embeddings
from apps.skills.models import Skill
from config.celery import app, ping

pytestmark = pytest.mark.integration
PDF = Path(__file__).parent / "fixtures" / "resumes" / "single_column.pdf"
JOB = Path(__file__).parent / "fixtures" / "jobs" / "backend_developer.txt"


@contextmanager
def running_worker(log_path, **env):
    """Run a real worker on a unique queue, away from any developer worker."""
    queue = f"test-{uuid.uuid4().hex}"
    with log_path.open("w") as log:
        worker = subprocess.Popen(
            [sys.executable, "-m", "celery", "-A", "config", "worker",
             "--pool=solo", "--without-gossip", "-Q", queue, "-n", f"{queue}@localhost", "-l", "info"],
            cwd=settings.BASE_DIR,
            # Tasks queued by the worker itself must stay on this queue too.
            env={**os.environ, "CELERY_QUEUE": queue, **env}, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            yield queue
        except BaseException as exc:
            exc.add_note(f"Worker log:\n{log_path.read_text()}")
            raise
        finally:
            worker.terminate()
            worker.wait(timeout=10)
            with app.connection_for_write() as broker:
                broker.default_channel.queue_delete(queue)
                # A terminated worker leaves its queue registrations in Redis.
                redis = broker.default_channel.client
                redis.delete(f"_kombu.binding.{queue}")
                redis.srem("_kombu.binding.celery.pidbox", *(
                    m for m in redis.smembers("_kombu.binding.celery.pidbox") if queue.encode() in m
                ), "")


def test_real_worker_executes_task(tmp_path):
    with running_worker(tmp_path / "worker.log") as queue:
        result = ping.apply_async(queue=queue, expires=60)
        assert result.get(timeout=45) == "pong"
        result.forget()


@pytest.mark.django_db(transaction=True)
def test_uploaded_resume_is_parsed_and_analyzed_by_a_real_worker(tmp_path, settings, monkeypatch):
    settings.MEDIA_ROOT = tmp_path / "media"
    db = connection.settings_dict
    assert db["NAME"].startswith("test_")
    url = f"postgres://{db['USER']}:{db['PASSWORD']}@{db['HOST']}:{db['PORT']}/{db['NAME']}"
    user = get_user_model().objects.create_user(username="candidate")
    for name in ("Python", "COBOL"):
        Skill.objects.create(name=name, canonical_name=name)

    with running_worker(tmp_path / "worker.log", DATABASE_URL=url, MEDIA_ROOT=str(settings.MEDIA_ROOT)) as queue:
        monkeypatch.setattr(
            parse_resume_task, "delay",
            lambda resume_id: parse_resume_task.apply_async([resume_id], queue=queue, expires=60))
        resume = services.create_resume(user, SimpleUploadedFile("cv.pdf", PDF.read_bytes()))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            resume.refresh_from_db()
            if resume.status == ParsingStatus.FAILED or resume.embedding is not None:
                break
            time.sleep(0.2)
        assert resume.status == ParsingStatus.COMPLETED, resume.parsed_json
        assert resume.parsed_json["contact"]["email"] == "priya.sharma@example.com"
        assert resume.embedding is not None
        assert list(resume.resume_skills.values_list("skill__name", flat=True)) == ["Python"]
        assert [r.pk for r in search_resumes(user, "Python developer")] == [resume.pk]


@pytest.mark.django_db(transaction=True)
def test_job_is_analyzed_by_a_real_worker_and_matched(tmp_path, monkeypatch):
    db = connection.settings_dict
    assert db["NAME"].startswith("test_")
    url = f"postgres://{db['USER']}:{db['PASSWORD']}@{db['HOST']}:{db['PORT']}/{db['NAME']}"
    user = get_user_model().objects.create_user(username="candidate")
    load_catalog(read_catalog())
    refresh_skill_embeddings()
    parsed = parse_resume(PDF.read_bytes())
    resume = Resume.objects.create(
        user=user, file_name="cv.pdf", storage_url="x", file_size_bytes=1, mime_type="application/pdf",
        status=ParsingStatus.COMPLETED, raw_text=parsed.text, parsed_json=parsed.data)
    analyze_resume(resume.pk)

    with running_worker(tmp_path / "worker.log", DATABASE_URL=url) as queue:
        monkeypatch.setattr(
            analyze_job_task, "delay",
            lambda job_id: analyze_job_task.apply_async([job_id], queue=queue, expires=60))
        job = create_job(user, "Backend Developer", JOB.read_text(encoding="utf-8"))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline and job_status(job) is JobStatus.PENDING:
            time.sleep(0.2)
            job.refresh_from_db()
        assert job_status(job) is JobStatus.COMPLETED, job.parsed_requirements

    report = match_resume_to_job(user, resume.pk, job.pk)
    # Technical: 5 of 7 required and 1 of 3 preferred = 5.5 of 8.5, x 65 = 42.06.
    # Experience: more than the 3 years asked for = 25. Communication is not in the resume = 0.
    assert {name: part["points"] for name, part in report["parts"].items()} == {
        "technical": "42.06", "experience": "25.00", "soft": "0.00"}
    assert report["overall_score"] == "67.06"
    assert {e["skill"] for e in report["matched_skills"]} == {
        "REST APIs", "Django", "Python", "PostgreSQL", "Docker", "Redis"}
    assert "PostgreSQL" in [
        held["skill"] for e in report["related_skills"] if e["skill"] == "MySQL" for held in e["related_skills_held"]]
