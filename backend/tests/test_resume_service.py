import uuid
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from kombu.exceptions import OperationalError

from ai.parsing.errors import ResumeParseError
from apps.resumes import services
from apps.resumes.models import ParsingStatus, Resume
from apps.resumes.tasks import analyze_resume_task, parse_resume_task

pytestmark = pytest.mark.django_db
PDF = (Path(__file__).parent / "fixtures" / "resumes" / "single_column.pdf").read_bytes()


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="candidate")


def upload(user, data=PDF, name="cv.pdf"):
    return services.create_resume(user, SimpleUploadedFile(name, data))


def test_upload_queues_and_parses(user, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(parse_resume_task, "delay", parse_resume_task)  # Run inline.
    monkeypatch.setattr(analyze_resume_task, "delay", lambda resume_id: None)
    with django_capture_on_commit_callbacks(execute=True):
        resume = upload(user)
        assert resume.status == ParsingStatus.PENDING

    resume.refresh_from_db()
    assert resume.status == ParsingStatus.COMPLETED
    assert resume.mime_type == "application/pdf"
    assert "Acme Technologies" in resume.raw_text
    assert resume.parsed_json["contact"]["name"] == "Priya Sharma"


def test_file_name_cannot_choose_the_storage_path(user):
    resume = upload(user, name="../../evil.exe")
    assert resume.storage_url.replace("\\", "/").startswith(f"resumes/{user.pk}/")
    assert resume.storage_url.endswith(".pdf")


def test_rejected_upload_leaves_nothing_behind(user, tmp_path):
    with pytest.raises(ResumeParseError):
        upload(user, data=b"not a resume")
    assert not Resume.objects.exists()
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_unreadable_resume_is_marked_failed_with_a_reason(user):
    resume = upload(user, data=b"%PDF-1.7 garbage")
    services.process_resume(resume.pk)
    resume.refresh_from_db()
    assert resume.status == ParsingStatus.FAILED
    assert resume.parsed_json["error"]["code"] == "corrupt_file"


def test_unexpected_error_is_marked_failed_and_raised(user):
    resume = upload(user)
    default_storage.delete(resume.storage_url)
    with pytest.raises(FileNotFoundError):
        services.process_resume(resume.pk)
    resume.refresh_from_db()
    assert resume.status == ParsingStatus.FAILED
    assert resume.parsed_json["error"]["code"] == "internal_error"


def test_completed_resume_is_not_parsed_again(user, monkeypatch):
    resume = upload(user)
    services.process_resume(resume.pk)
    monkeypatch.setattr(services, "parse_resume_isolated", lambda data: pytest.fail("parsed twice"))
    services.process_resume(resume.pk)


def test_queue_outage_is_reported(user, monkeypatch, django_capture_on_commit_callbacks):
    def unavailable(resume_id):
        raise OperationalError("redis down")

    monkeypatch.setattr(parse_resume_task, "delay", unavailable)
    with django_capture_on_commit_callbacks(execute=True):
        resume = upload(user)
    resume.refresh_from_db()
    assert resume.parsed_json["error"]["code"] == "queue_unavailable"


def test_a_missing_resume_is_ignored():
    services.process_resume(uuid.uuid4())
    assert not Resume.objects.exists()
