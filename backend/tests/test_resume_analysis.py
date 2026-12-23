from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import CommandError, call_command
from kombu.exceptions import OperationalError

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.resumes import analysis, services
from apps.resumes.analysis import analyze_resume
from apps.resumes.models import ParsingStatus, Resume, ResumeSkill
from apps.resumes.tasks import analyze_resume_task
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db
PDF = (Path(__file__).parent / "fixtures" / "resumes" / "single_column.pdf").read_bytes()
VECTOR = [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)
SECTIONS = {
    "header": "Ruby Sharma\nPython Developer\nruby@example.com | +91 98765 43210",
    "skills": "Python, Go, Excel",
    "experience": "• Built Python services on Kubernetes",
    "education": "B.E. Electronics and Communication",
    "interests": "Docker",
}


@pytest.fixture(autouse=True)
def embedded(monkeypatch):
    texts = []
    monkeypatch.setattr(analysis, "embed_document", lambda text: texts.append(text) or VECTOR)
    return texts


@pytest.fixture(autouse=True)
def skills():
    for name, *aliases in [("Python",), ("Go", "Golang"), ("Microsoft Excel", "Excel"), ("Ruby",),
                           ("Kubernetes",), ("Communication",), ("Docker",)]:
        Skill.objects.create(name=name, canonical_name=name, aliases=aliases)


@pytest.fixture
def make_resume():
    user = get_user_model().objects.create_user(username="candidate")

    def _make(sections=SECTIONS, **extra):
        values = {"status": ParsingStatus.COMPLETED, "storage_url": "x", **extra}
        return Resume.objects.create(
            user=user, file_name="cv.pdf", file_size_bytes=1, mime_type="application/pdf",
            parsed_json={"contact": {"name": "Ruby Sharma"}, "sections": sections}, **values)

    return _make


def found(resume):
    return set(resume.resume_skills.values_list("skill__name", flat=True))


def test_saves_skills_with_evidence_and_an_embedding(make_resume, embedded):
    resume = make_resume()
    analyze_resume(resume.pk)
    resume.refresh_from_db()
    # Not Ruby (a person's name), Communication (a degree) or Docker (an interest).
    assert found(resume) == {"Python", "Go", "Microsoft Excel", "Kubernetes"}
    python = resume.resume_skills.get(skill__name="Python")
    assert python.source_context == "Python Developer"  # Preferred over the plain skills list.
    assert list(resume.embedding) == VECTOR
    assert "Python Developer" in embedded[0]
    assert "example.com" not in embedded[0] and "Sharma" not in embedded[0]


def test_coursework_is_not_a_skill_but_coding_practice_is(make_resume):
    resume = make_resume(sections={"coursework": "Kubernetes, Docker", "coding_practice": "Weekly Python puzzles"})
    analyze_resume(resume.pk)
    assert found(resume) == {"Python"}


def test_repeat_run_keeps_rows_and_edits(make_resume):
    resume = make_resume()
    analyze_resume(resume.pk)
    resume.resume_skills.filter(skill__name="Python").update(years_of_experience=5, source_context="Mine")
    resume.resume_skills.filter(skill__name="Go").update(is_deleted=True)
    before = list(ResumeSkill.objects.order_by("pk").values())
    analyze_resume(resume.pk)
    assert list(ResumeSkill.objects.order_by("pk").values()) == before


@pytest.mark.parametrize("extra", [{"status": ParsingStatus.FAILED}, {"is_deleted": True}])
def test_unparsed_and_deleted_resumes_are_skipped(make_resume, extra):
    resume = make_resume(**extra)
    analyze_resume(resume.pk)
    assert not found(resume)


def test_deleted_skills_are_not_matched(make_resume):
    Skill.objects.filter(name="Python").update(is_deleted=True)
    resume = make_resume()
    analyze_resume(resume.pk)
    assert "Python" not in found(resume)


def test_failure_is_logged_and_leaves_the_resume_parsed(make_resume, monkeypatch, caplog):
    def fail(text):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(analysis, "embed_document", fail)
    resume = make_resume()
    with pytest.raises(RuntimeError):
        analyze_resume_task(str(resume.pk))
    resume.refresh_from_db()
    assert resume.status == ParsingStatus.COMPLETED
    assert resume.embedding is None
    assert found(resume)  # Saved before the embedding step.
    assert f"Analysis failed for resume {resume.pk}" in caplog.text


def test_parsing_queues_analysis_only_on_success(
    make_resume, monkeypatch, django_capture_on_commit_callbacks, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    queued = []
    monkeypatch.setattr(analyze_resume_task, "delay", queued.append)
    bad, good = (
        make_resume(status=ParsingStatus.PENDING, storage_url=default_storage.save("cv.pdf", ContentFile(data)))
        for data in (b"%PDF-1.7 garbage", PDF)
    )
    with django_capture_on_commit_callbacks(execute=True):
        services.process_resume(bad.pk)
        services.process_resume(good.pk)
    assert queued == [str(good.pk)]


def test_queue_outage_leaves_the_resume_parsed(make_resume, monkeypatch, caplog):
    def unavailable(resume_id):
        raise OperationalError("redis down")

    monkeypatch.setattr(analyze_resume_task, "delay", unavailable)
    resume = make_resume()
    services._enqueue_analysis(resume.pk)
    resume.refresh_from_db()
    assert resume.status == ParsingStatus.COMPLETED
    assert "Could not queue analysis" in caplog.text


def run_command(**options):
    out = StringIO()
    call_command("analyze_resumes", stdout=out, **options)
    return out.getvalue()


def test_backfill_command(make_resume):
    pending = make_resume()
    done = make_resume(embedding=VECTOR)
    make_resume(status=ParsingStatus.FAILED)

    output = run_command(dry_run=True)
    assert str(pending.pk) in output and "1 resumes to analyze" in output
    assert not ResumeSkill.objects.exists()

    assert "1 resumes analyzed" in run_command()
    assert found(pending) and not found(done)
    assert "0 resumes analyzed" in run_command()
    assert "2 resumes analyzed" in run_command(all=True)
    assert found(done)


def test_backfill_continues_after_a_failure(make_resume):
    broken = make_resume(sections={"skills": None})
    good = make_resume()
    with pytest.raises(CommandError, match="1 resumes analyzed, 1 failed"):
        run_command()
    assert not found(broken) and found(good)
