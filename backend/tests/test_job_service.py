from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from kombu.exceptions import OperationalError

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.jobs import services
from apps.jobs.models import JobDescription, JobSkill
from apps.jobs.services import MAX_CHARS, JobError, JobStatus, analyze_job, create_job, job_status
from apps.jobs.tasks import analyze_job_task
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db
VECTOR = [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)
TEXT = (Path(__file__).parent / "fixtures" / "jobs" / "backend_developer.txt").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def embedded(monkeypatch):
    texts = []
    monkeypatch.setattr(services, "embed_document", lambda text: texts.append(text) or VECTOR)
    return texts


@pytest.fixture(autouse=True)
def skills():
    for name in ("Python", "Django", "Docker", "Redis", "Java", "Ruby"):
        Skill.objects.create(name=name, canonical_name=name)


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="candidate")


def rows(job):
    return {row.skill.name: row.is_required for row in job.job_skills.select_related("skill")}


def test_job_is_analyzed_after_commit(user, monkeypatch, embedded, django_capture_on_commit_callbacks):
    monkeypatch.setattr(analyze_job_task, "delay", analyze_job_task)  # Run inline.
    with django_capture_on_commit_callbacks(execute=True):
        job = create_job(user, "Senior  Ruby Developer", TEXT, company="Northwind Labs")
        assert job_status(job) is JobStatus.PENDING

    job.refresh_from_db()
    assert job_status(job) is JobStatus.COMPLETED
    assert (job.title, job.company, job.location) == ("Senior Ruby Developer", "Northwind Labs", None)
    assert rows(job) == {"Python": True, "Django": True, "Docker": True, "Redis": False, "Ruby": True}
    assert job.min_years_experience == 3
    assert list(job.embedding) == VECTOR
    assert "Health insurance" not in embedded[0]

    details = {item["text"]: item for item in job.parsed_requirements["skills"]}
    assert details["Ruby"]["source"] == "Senior Ruby Developer" and details["Ruby"]["assumed"]
    assert not details["Python"]["assumed"]


def test_repeat_run_changes_nothing(user, embedded):
    job = create_job(user, "Developer", TEXT)
    analyze_job(job.pk)
    before = (JobDescription.objects.values().get(), list(JobSkill.objects.order_by("pk").values()))
    analyze_job(job.pk)
    after = (JobDescription.objects.values().get(), list(JobSkill.objects.order_by("pk").values()))
    assert len(embedded) == 1
    for old, new in ((before[0], after[0]),):
        assert {k: v for k, v in old.items() if k != "embedding"} == {k: v for k, v in new.items() if k != "embedding"}
    assert after[1] == before[1]


def test_edits_made_before_a_retry_are_kept(user):
    job = create_job(user, "Developer", TEXT)
    services._mark_failed(job.pk, "internal_error", "x")
    JobDescription.objects.update(min_years_experience=7)
    python, docker = (Skill.objects.get(name=name) for name in ("Python", "Docker"))
    JobSkill.objects.create(job_description=job, skill=python, is_required=False, minimum_years=9)
    JobSkill.objects.create(job_description=job, skill=docker, is_deleted=True)

    analyze_job(job.pk)

    job.refresh_from_db()
    assert job_status(job) is JobStatus.COMPLETED
    assert job.min_years_experience == 7
    edited = job.job_skills.get(skill=python)
    assert (edited.is_required, edited.minimum_years) == (False, Decimal(9))
    assert job.job_skills.get(skill=docker).is_deleted


@pytest.mark.parametrize(
    "title, text, code",
    [
        ("Developer", "", "too_short"),
        ("Developer", "Python 123 !!!", "too_short"),
        ("Developer", "x" * (MAX_CHARS + 1), "too_long"),
        ("Developer", "\ufdfa" * 5_000, "too_long"),  # One character that expands to 18.
        ("  \x00 ", TEXT, "no_title"),
        ("x" * 201, TEXT, "title_too_long"),
    ],
)
def test_unusable_text_is_rejected(user, title, text, code):
    with pytest.raises(JobError) as error:
        create_job(user, title, text)
    assert error.value.code == code
    assert not JobDescription.objects.exists()


def test_control_characters_are_removed(user):
    job = create_job(user, "Dev\x00eloper", TEXT + "\x00")
    assert "\x00" not in job.title + job.raw_text


def test_a_job_needs_an_owner():
    with pytest.raises(JobError, match="belong to a user"):
        create_job(None, "Developer", TEXT)


def test_job_without_known_skills_completes_with_a_warning(user):
    job = create_job(user, "Pastry chef", "We bake bread and cakes every morning in a small and friendly kitchen.")
    analyze_job(job.pk)
    job.refresh_from_db()
    assert job_status(job) is JobStatus.COMPLETED
    assert job.parsed_requirements["warnings"] == ["no_skills_found"]


def test_failure_is_recorded_and_can_be_retried(user, monkeypatch, caplog):
    job = create_job(user, "Developer", TEXT)
    with monkeypatch.context() as patch:
        patch.setattr(services, "embed_document", lambda text: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            analyze_job_task(str(job.pk))
    job.refresh_from_db()
    assert job_status(job) is JobStatus.FAILED
    assert job.parsed_requirements["error"]["code"] == "internal_error"
    assert "division" not in job.parsed_requirements["error"]["message"]
    assert not rows(job)
    assert f"Analysis failed for job {job.pk}" in caplog.text

    analyze_job(job.pk)
    job.refresh_from_db()
    assert job_status(job) is JobStatus.COMPLETED


def test_queue_outage_is_reported(user, monkeypatch, django_capture_on_commit_callbacks):
    def unavailable(job_id):
        raise OperationalError("redis down")

    monkeypatch.setattr(analyze_job_task, "delay", unavailable)
    with django_capture_on_commit_callbacks(execute=True):
        job = create_job(user, "Developer", TEXT)
    job.refresh_from_db()
    assert job.parsed_requirements["error"]["code"] == "queue_unavailable"


def test_command_analyzes_pending_and_failed_jobs(user, monkeypatch):
    pending, failed, done, deleted = (create_job(user, f"Job {n}", TEXT) for n in range(4))
    services._mark_failed(failed.pk, "queue_unavailable", "x")
    analyze_job(done.pk)
    JobDescription.objects.filter(pk=deleted.pk).update(is_deleted=True)

    def run(**options):
        out = StringIO()
        call_command("analyze_jobs", stdout=out, **options)
        return out.getvalue()

    output = run(dry_run=True)
    assert "2 jobs to analyze" in output and str(pending.pk) in output
    assert not rows(pending)
    assert "2 jobs analyzed" in run()
    assert rows(pending) and rows(failed) and not rows(deleted)
    assert "0 jobs analyzed" in run()

    create_job(user, "Broken", TEXT)
    monkeypatch.setattr(services, "embed_document", lambda text: 1 / 0)
    with pytest.raises(CommandError, match="1 failed"):
        run()
