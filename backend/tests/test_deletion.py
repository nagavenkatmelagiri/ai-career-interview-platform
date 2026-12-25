"""Deleting erases rows and files for good, and never touches anyone else's."""
from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from apps.accounts.management.commands import erase_leftovers
from apps.interviews.models import InterviewSession, InterviewTurn
from apps.interviews.tasks import check_answer_task, write_questions_task
from apps.jobs.models import JobDescription, JobSkill
from apps.jobs.services import analyze_job
from apps.jobs.tasks import analyze_job_task
from apps.matching.models import MatchAnalysis
from apps.resumes import services
from apps.resumes.analysis import analyze_resume
from apps.resumes.models import Resume, ResumeSkill
from apps.resumes.tasks import parse_resume_task
from apps.skills.models import Skill
from core import deletion
from core.deletion import erase_account, erase_job, erase_resume
from tests.test_security import PASSWORD, PDF, client_for

User = get_user_model()
# The files go only after a real commit.
pytestmark = pytest.mark.django_db(transaction=True)
MODELS = (Resume, ResumeSkill, JobDescription, JobSkill, MatchAnalysis, InterviewSession, InterviewTurn)


@pytest.fixture(autouse=True)
def nothing_real(settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = tmp_path
    for task in (parse_resume_task, analyze_job_task):
        monkeypatch.setattr(task, "delay", lambda *args: None)


@pytest.fixture
def people():
    """Two people with a resume, job, comparison and interview each, sharing one skill."""
    skill = Skill.objects.create(name="Python", canonical_name="Python")
    return [fill(User.objects.create_user(username=n, email=f"{n}@example.com", password=PASSWORD), skill)
            for n in ("owner", "other")]


def fill(user, skill):
    resume = services.create_resume(user, SimpleUploadedFile("cv.pdf", PDF))
    job = JobDescription.objects.create(user=user, title="Developer", raw_text="text", parsed_requirements={})
    ResumeSkill.objects.create(resume=resume, skill=skill)
    JobSkill.objects.create(job_description=job, skill=skill)
    MatchAnalysis.objects.create(
        user=user, resume=resume, job_description=job, overall_score=0, hard_skill_score=0, soft_skill_score=0,
        experience_score=0)
    InterviewTurn.objects.create(
        session=InterviewSession.objects.create(user=user, resume=resume, job_description=job), turn_order=1,
        question_text="What is a tuple?")
    return user


def rows():
    return [model.objects.count() for model in MODELS]


def files(tmp_path):
    return sorted(path for path in tmp_path.rglob("*") if path.is_file())


def test_a_resume_goes_with_everything_made_from_it(people, tmp_path):
    resume = people[0].resumes.get()
    assert client_for(people[0]).delete(f"/api/v1/resumes/{resume.pk}/").status_code == 204
    assert rows() == [1, 1, 2, 2, 1, 1, 1]  # The job stays.
    assert files(tmp_path) == [tmp_path / people[1].resumes.get().storage_url]
    assert Skill.objects.count() == 1


def test_a_job_goes_with_everything_made_from_it(people, tmp_path):
    job = people[0].job_descriptions.get()
    assert client_for(people[0]).delete(f"/api/v1/jobs/{job.pk}/").status_code == 204
    assert rows() == [2, 2, 1, 1, 1, 1, 1]
    assert len(files(tmp_path)) == 2 and Skill.objects.count() == 1


def test_one_interview_goes_alone(people):
    interview = people[0].interview_sessions.get()
    path = f"/api/v1/interviews/{interview.pk}/"
    client = client_for(people[0])
    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 404
    assert rows() == [2, 2, 2, 2, 2, 1, 1]


def test_an_account_goes_with_everything_in_it(people, tmp_path):
    client, path = client_for(people[0]), "/api/v1/auth/me/delete"
    for body in ({}, {"password": "wrong"}, {"password": PASSWORD + " "}):
        assert client.post(path, body, format="json").status_code == 400
    assert rows() == [2] * 7

    assert client.post(path, {"password": PASSWORD}, format="json").status_code == 204
    assert rows() == [1] * 7
    assert list(User.objects.all()) == [people[1]]
    assert files(tmp_path) == [tmp_path / people[1].resumes.get().storage_url]
    assert not (tmp_path / "resumes" / str(people[0].pk)).exists()
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client_for(people[1]).get("/api/v1/resumes/").json()["count"] == 1


def test_account_deletion_needs_a_login():
    from rest_framework.test import APIClient

    assert APIClient().post("/api/v1/auth/me/delete", {"password": PASSWORD}).status_code == 401


def test_nothing_is_lost_when_the_database_refuses(people, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("database problem")

    monkeypatch.setattr(User, "delete", fail)
    with pytest.raises(RuntimeError):
        erase_account(people[0])
    assert rows() == [2] * 7
    assert len(files(tmp_path)) == 2

    with pytest.raises(RuntimeError), transaction.atomic():
        erase_resume(people[0].resumes.get())
        raise RuntimeError
    assert rows() == [2] * 7
    assert len(files(tmp_path)) == 2


def test_a_missing_file_does_not_stop_a_deletion(people):
    resume = people[0].resumes.get()
    default_storage.delete(resume.storage_url)
    erase_resume(resume)
    erase_resume(resume)  # A second click.
    assert Resume.objects.count() == 1


def test_a_file_that_cannot_be_removed_is_reported_and_found_later(people, tmp_path, monkeypatch, caplog):
    def locked(path):
        raise PermissionError("in use")

    path = people[0].resumes.get().storage_url.replace("\\", "/")
    with monkeypatch.context() as patch:
        patch.setattr(deletion.default_storage, "delete", locked)
        assert client_for(people[0]).delete(f"/api/v1/resumes/{people[0].resumes.get().pk}/").status_code == 204
    assert path in caplog.text.replace("\\", "/") and default_storage.exists(path)

    assert "0 files without a resume" in leftovers()  # Too new: it could be an upload in progress.
    monkeypatch.setattr(erase_leftovers, "MIN_FILE_AGE", timedelta(seconds=-60))
    assert "1 files without a resume" in leftovers()
    assert default_storage.exists(path)
    assert "Erased." in leftovers("--erase")
    assert files(tmp_path) == [tmp_path / people[1].resumes.get().storage_url]


# --- Work in progress ---------------------------------------------------------


def test_queued_work_for_deleted_items_does_nothing(people):
    resume, job = people[0].resumes.get(), people[0].job_descriptions.get()
    interview = people[0].interview_sessions.get()
    turn = interview.turns.get()
    erase_account(people[0])
    before = rows()
    services.process_resume(resume.pk)
    analyze_resume(resume.pk)
    analyze_job(job.pk)
    write_questions_task(str(interview.pk), "work")
    check_answer_task(str(turn.pk), "work")
    assert rows() == before


@pytest.mark.parametrize("outcome", ["success", "error"])
def test_a_resume_deleted_while_it_is_read_does_not_come_back(people, tmp_path, monkeypatch, outcome):
    resume = people[0].resumes.get()
    parsed = services.parse_resume_isolated(PDF)
    queued = []
    monkeypatch.setattr(services, "_enqueue_analysis", queued.append)

    def delete_meanwhile(data):
        with monkeypatch.context() as patch:  # The file is still open, so Windows refuses.
            patch.setattr(deletion.default_storage, "delete", lambda path: (_ for _ in ()).throw(PermissionError()))
            erase_resume(resume)
        if outcome == "error":
            raise RuntimeError("the file is gone")
        return parsed

    monkeypatch.setattr(services, "parse_resume_isolated", delete_meanwhile)
    services.process_resume(resume.pk)
    assert Resume.objects.count() == 1 and queued == []
    assert files(tmp_path) == [tmp_path / people[1].resumes.get().storage_url]


def test_items_deleted_while_skills_are_found_do_not_come_back(people, monkeypatch):
    resume, job = people[0].resumes.get(), people[0].job_descriptions.get()
    Resume.objects.filter(pk=resume.pk).update(
        status="COMPLETED", parsed_json={"sections": {"skills": "Python"}}, raw_text="Python")
    JobDescription.objects.filter(pk=job.pk).update(parsed_requirements=None, raw_text="Python needed")

    def deleting(erase, item):
        def build():
            erase(item)
            from apps.skills.matching import build_matcher

            return build_matcher()
        return build

    monkeypatch.setattr("apps.resumes.analysis.build_matcher", deleting(erase_resume, resume))
    monkeypatch.setattr("apps.jobs.services.build_matcher", deleting(erase_job, job))
    monkeypatch.setattr("apps.jobs.services.embed_document", lambda text: None)
    analyze_resume(resume.pk)
    analyze_job(job.pk)
    assert rows() == [1, 1, 1, 1, 1, 1, 1]


# --- Items hidden by earlier versions -----------------------------------------


def leftovers(*options):
    output = StringIO()
    call_command("erase_leftovers", *options, stdout=output)
    return output.getvalue()


def test_hidden_items_are_listed_and_erased_only_on_request(people, tmp_path):
    Resume.objects.filter(user=people[0]).update(is_deleted=True, deleted_at=timezone.now())
    JobDescription.objects.filter(user=people[0]).update(is_deleted=True)
    report = leftovers()
    for line in ("1 hidden resumes", "1 hidden jobs", "1 interviews of hidden", "1 comparisons of hidden"):
        assert line in report
    assert "Nothing was changed" in report
    assert rows() == [2] * 7

    leftovers("--erase")
    assert rows() == [1] * 7
    assert User.objects.count() == 2 and len(files(tmp_path)) == 1
