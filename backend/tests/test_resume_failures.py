"""What a person sees when processing a resume fails at any step, and how they can try again."""
from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from kombu.exceptions import OperationalError
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.jobs.models import JobDescription
from apps.resumes import analysis, services
from apps.resumes.analysis import analyze_resume
from apps.resumes.models import ParsingStatus, Resume
from apps.resumes.tasks import analyze_resume_task, parse_resume_task
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db
PDF = (Path(__file__).parent / "fixtures" / "resumes" / "single_column.pdf").read_bytes()
VECTOR = [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture(autouse=True)
def queued(monkeypatch):
    """Records queued work as (step, resume id) instead of sending it to Redis."""
    calls = []
    monkeypatch.setattr(parse_resume_task, "delay", lambda resume_id: calls.append(("parse", resume_id)))
    monkeypatch.setattr(analyze_resume_task, "delay", lambda resume_id: calls.append(("analyze", resume_id)))
    return calls


@pytest.fixture(autouse=True)
def model(monkeypatch):
    """The embedding model. Set `problem` to make it fail, or `vector` to change its answer."""
    class Model:
        problem, vector = None, VECTOR

    def embed(text):
        if Model.problem:
            raise Model.problem
        return Model.vector

    monkeypatch.setattr(analysis, "embed_document", embed)
    return Model


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="candidate")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def make_resume(user):
    def _make(**values):
        return Resume.objects.create(**{
            "user": user, "file_name": "cv.pdf", "file_size_bytes": len(PDF), "mime_type": "application/pdf",
            "storage_url": default_storage.save("cv.pdf", ContentFile(PDF)), "status": ParsingStatus.COMPLETED,
            "parsed_json": {"contact": {"name": "Priya"}, "sections": {"skills": "Python"}}, **values})

    return _make


@pytest.fixture
def retry(api, django_capture_on_commit_callbacks):
    def _retry(resume):
        with django_capture_on_commit_callbacks(execute=True):
            return api.post(f"/api/v1/resumes/{resume.pk}/retry/")

    return _retry


def status(api, resume):
    body = api.get(f"/api/v1/resumes/{resume.pk}/status/").json()
    return body["status"], (body["error"] or {}).get("code"), body["ready_to_match"], body["can_retry"]


def make_old(resume):
    Resume.objects.filter(pk=resume.pk).update(updated_at=timezone.now() - timedelta(minutes=16))


def test_a_failed_analysis_is_shown_and_a_retry_finishes_it(api, make_resume, model, queued, retry):
    Skill.objects.create(name="Python", canonical_name="Python")
    resume = make_resume()
    model.problem = RuntimeError("secret C:\\models")
    with pytest.raises(RuntimeError):
        analyze_resume_task(str(resume.pk))
    assert status(api, resume) == ("FAILED", "analysis_failed", False, True)

    # The text that was read stays visible, without the internal note or the cause.
    detail = api.get(f"/api/v1/resumes/{resume.pk}/")
    assert detail.json()["parsed_data"] == {"contact": {"name": "Priya"}, "sections": {"skills": "Python"}}
    assert "secret" not in detail.content.decode()
    assert api.get("/api/v1/resumes/").json()["results"][0]["status"] == "FAILED"

    response = retry(resume)
    assert response.status_code == 200
    assert (response.json()["status"], response.json()["error"]) == ("COMPLETED", None)
    assert queued == [("analyze", str(resume.pk))]

    model.problem = None
    analyze_resume_task(str(resume.pk))
    assert status(api, resume) == ("COMPLETED", None, True, False)


@pytest.mark.django_db(transaction=True)  # Real commits, so queueing happens before the answer is written.
def test_a_queue_outage_after_reading_is_shown(api, make_resume, monkeypatch):
    def unavailable(resume_id):
        raise OperationalError("redis down")

    monkeypatch.setattr(analyze_resume_task, "delay", unavailable)
    resume = make_resume()
    services._enqueue_analysis(resume.pk)
    assert status(api, resume) == ("FAILED", "queue_unavailable", False, True)
    # Still down: the answer to the retry says so at once.
    body = api.post(f"/api/v1/resumes/{resume.pk}/retry/").json()
    assert (body["status"], body["error"]["code"], body["can_retry"]) == ("FAILED", "queue_unavailable", True)


@pytest.mark.parametrize("step, before", [("analyze", "COMPLETED"), ("parse", "PROCESSING"), ("parse", "PENDING")])
def test_work_that_stopped_is_shown_after_a_while_and_can_be_retried(api, make_resume, queued, retry, step, before):
    resume = make_resume(status=before)
    assert status(api, resume) == (before, None, False, False)
    make_old(resume)
    assert status(api, resume) == ("FAILED", "stalled", False, True)
    assert retry(resume).json()["error"] is None
    assert queued == [(step, str(resume.pk))]
    # The time starts again, and a second click changes nothing.
    assert status(api, resume)[0] == ("COMPLETED" if step == "analyze" else "PENDING")
    assert retry(resume).status_code == 200
    assert len(queued) == 1


def test_an_old_ready_resume_is_not_stalled(api, make_resume, queued, retry):
    resume = make_resume(embedding=VECTOR)
    make_old(resume)
    assert status(api, resume) == ("COMPLETED", None, True, False)
    assert retry(resume).json()["ready_to_match"] is True
    assert queued == []


def test_a_file_that_failed_by_accident_is_read_again(api, make_resume, queued, retry):
    resume = make_resume(status="FAILED", parsed_json={"error": {"code": "internal_error", "message": "x"}})
    assert retry(resume).json()["status"] == "PENDING"
    assert queued == [("parse", str(resume.pk))]
    services.process_resume(resume.pk)
    resume.refresh_from_db()
    assert resume.parsed_json["contact"]["name"] == "Priya Sharma"


def test_an_unusable_file_cannot_be_retried(api, make_resume, queued, retry):
    error = {"code": "password_protected", "message": "The PDF is password-protected."}
    resume = make_resume(status="FAILED", parsed_json={"error": error})
    assert status(api, resume) == ("FAILED", "password_protected", False, False)
    response = retry(resume)
    assert (response.status_code, response.json()["code"]) == (409, "cannot_retry")
    assert queued == []
    resume.refresh_from_db()
    assert resume.parsed_json == {"error": error}


def test_a_resume_with_nothing_to_analyze_says_so(api, make_resume, model):
    model.vector = None
    resume = make_resume(parsed_json={"sections": {}})
    with pytest.raises(Exception, match="too little text"):
        analyze_resume(resume.pk)
    assert status(api, resume) == ("FAILED", "too_little_text", False, False)


def test_a_failed_repeat_does_not_spoil_a_finished_resume(api, make_resume, model, monkeypatch):
    resume = make_resume(embedding=VECTOR)
    model.problem = RuntimeError("model unavailable")
    with pytest.raises(RuntimeError):
        analyze_resume(resume.pk)
    assert status(api, resume) == ("COMPLETED", None, True, False)

    # Two overlapping reads, of which the slower one fails.
    slow = make_resume(status="PENDING", parsed_json=None)

    def finished_meanwhile(data):
        Resume.objects.filter(pk=slow.pk).update(status="COMPLETED", parsed_json={"sections": {}}, embedding=VECTOR)
        raise MemoryError

    monkeypatch.setattr(services, "parse_resume_isolated", finished_meanwhile)
    with pytest.raises(MemoryError):
        services.process_resume(slow.pk)
    assert status(api, slow) == ("COMPLETED", None, True, False)
    assert default_storage.exists(slow.storage_url)


def test_a_failed_resume_cannot_be_compared(api, user, make_resume):
    job = JobDescription.objects.create(
        user=user, title="Developer", raw_text="x", embedding=VECTOR, parsed_requirements={"skills": []})
    resume = make_resume()
    path = f"/api/v1/jobs/{job.pk}/match/{resume.pk}/"
    assert api.post(path).json()["code"] == "resume_processing"
    services.record_analysis_error(resume.pk, "analysis_failed", "x")
    assert api.post(path).json()["code"] == "resume_failed"


def test_retries_share_the_upload_limit(api, make_resume, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"resume_upload": "1/hour"})
    path = f"/api/v1/resumes/{make_resume().pk}/retry/"
    assert [api.post(path).status_code for _ in range(2)] == [200, 429]
