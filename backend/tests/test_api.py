import json
import uuid
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import URLPattern, URLResolver, get_resolver
from kombu.exceptions import OperationalError
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.jobs.models import JobDescription, JobSkill
from apps.jobs.tasks import analyze_job_task
from apps.matching.models import MatchAnalysis
from apps.resumes.models import Resume, ResumeSkill
from apps.resumes.services import process_resume
from apps.resumes.tasks import parse_resume_task
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db
VECTOR = [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)
FIXTURES = Path(__file__).parent / "fixtures"
PDF = (FIXTURES / "resumes" / "single_column.pdf").read_bytes()
JOB_TEXT = (FIXTURES / "jobs" / "backend_developer.txt").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture(autouse=True)
def queued(monkeypatch):
    calls = []
    monkeypatch.setattr(parse_resume_task, "delay", calls.append)
    monkeypatch.setattr(analyze_job_task, "delay", calls.append)
    return calls


@pytest.fixture
def users():
    create = get_user_model().objects.create_user
    return create(username="owner"), create(username="other")


@pytest.fixture
def api(users):
    client = APIClient()
    client.force_authenticate(users[0])
    return client


@pytest.fixture
def other_api(users):
    client = APIClient()
    client.force_authenticate(users[1])
    return client


@pytest.fixture
def admin_api():
    client = APIClient()
    client.force_authenticate(get_user_model().objects.create_user(username="admin", is_staff=True))
    return client


def make_resume(user, **values):
    return Resume.objects.create(**{
        "user": user, "file_name": "cv.pdf", "storage_url": "resumes/secret-path.pdf", "file_size_bytes": 10,
        "mime_type": "application/pdf", "status": "COMPLETED", "embedding": VECTOR,
        "parsed_json": {"contact": {"name": "Priya"}, "total_experience_months": 24}, **values})


def make_job(user, **values):
    return JobDescription.objects.create(**{
        "user": user, "title": "Developer", "raw_text": "Python needed", "embedding": VECTOR,
        "parsed_requirements": {"skills": []}, **values})


def upload(api, data=PDF, name="cv.pdf"):
    return api.post("/api/v1/resumes/", {"file": SimpleUploadedFile(name, data)}, format="multipart")


# --- Access -------------------------------------------------------------------


def _api_paths(resolver=None, prefix=""):
    for entry in (resolver or get_resolver()).url_patterns:
        path = prefix + str(entry.pattern)
        if isinstance(entry, URLResolver):
            yield from _api_paths(entry, path)
        elif isinstance(entry, URLPattern) and path.startswith("api/v1/"):
            yield "/" + path


def test_everything_except_auth_needs_a_login():
    checked = 0
    for path in _api_paths():
        if path.startswith("/api/v1/auth/"):
            continue
        for name in ("resume_id", "job_id", "interview_id", "test_id", "question_id", "application_id"):
            path = path.replace(f"<uuid:{name}>", str(uuid.uuid4()))
        path = path.replace("<int:number>", "1")
        for method in ("get", "post", "delete", "options"):
            assert getattr(APIClient(), method)(path).status_code == 401, (method, path)
        checked += 1
    assert checked == 29


def test_another_users_objects_do_not_exist(users, api, other_api):
    resume, job = make_resume(users[0]), make_job(users[0])
    other_resume, other_job = make_resume(users[1]), make_job(users[1])
    paths = [f"/api/v1/resumes/{resume.pk}/", f"/api/v1/jobs/{job.pk}/"]
    for path in paths:
        assert other_api.get(path).status_code == 404
        assert other_api.get(path + "status/").status_code == 404
        assert other_api.delete(path).status_code == 404
        assert api.get(path).status_code == 200
    for job_id, resume_id in ((job.pk, resume.pk), (other_job.pk, resume.pk), (job.pk, other_resume.pk)):
        path = f"/api/v1/jobs/{job_id}/match/{resume_id}/"
        assert other_api.post(path).status_code == 404
        assert other_api.get(path).status_code == 404
    assert other_api.get(f"/api/v1/resumes/{resume.pk}/suggested-jobs/").status_code == 404
    assert other_api.get("/api/v1/resumes/").json()["count"] == 1
    assert other_api.get("/api/v1/jobs/").json()["count"] == 1
    assert not Resume.objects.filter(is_deleted=True).exists()


def test_ownerless_jobs_are_not_visible(api):
    job = make_job(None)
    assert api.get(f"/api/v1/jobs/{job.pk}/").status_code == 404
    assert api.get("/api/v1/jobs/").json()["count"] == 0


def test_unknown_and_malformed_ids(api):
    response = api.get(f"/api/v1/resumes/{uuid.uuid4()}/")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
    assert api.get("/api/v1/resumes/1/").status_code == 404


def test_unexpected_errors_reveal_nothing(api, monkeypatch, settings, caplog):
    settings.DEBUG = True

    def fail(*args):
        raise RuntimeError("secret C:\\path")

    monkeypatch.setattr("apps.resumes.views.create_resume", fail)
    response = upload(api)
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert "secret" not in response.content.decode()
    assert "secret" in caplog.text


# --- Resumes ------------------------------------------------------------------


def test_upload_and_read_a_resume(api, users, queued, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = upload(api, name="Priya CV.pdf")
    assert response.status_code == 201
    body = response.json()
    assert queued == [body["id"]]
    assert (body["status"], body["error"], body["ready_to_match"], body["file_name"]) == (
        "PENDING", None, False, "Priya CV.pdf")

    resume = Resume.objects.get(pk=body["id"])
    assert resume.user == users[0]
    detail = api.get(f"/api/v1/resumes/{resume.pk}/").json()
    assert detail["parsed_data"] is None and detail["skills"] == []


def test_resume_detail_has_skills_but_no_internal_fields(api, users):
    resume = make_resume(users[0], raw_text="full text")
    skill = Skill.objects.create(name="Python", canonical_name="Python")
    removed = Skill.objects.create(name="Java", canonical_name="Java")
    ResumeSkill.objects.create(resume=resume, skill=skill, source_context="Built with Python")
    ResumeSkill.objects.create(resume=resume, skill=removed, is_deleted=True)
    response = api.get(f"/api/v1/resumes/{resume.pk}/")
    body = response.json()
    assert body["parsed_data"]["contact"]["name"] == "Priya"
    assert body["skills"] == [{
        "skill": "Python", "category": "PROGRAMMING_LANGUAGE", "source": "Built with Python",
        "years_of_experience": None, "proficiency_level": None}]
    assert body["ready_to_match"] is True
    text = response.content.decode() + api.get("/api/v1/resumes/").content.decode()
    for hidden in ("storage", "secret-path", "embedding", "raw_text"):
        assert hidden not in text


def test_resume_status(api, users):
    def status(**values):
        return api.get(f"/api/v1/resumes/{make_resume(users[0], **values).pk}/status/").json()

    analyzing = status(embedding=None)
    assert (analyzing["status"], analyzing["ready_to_match"]) == ("COMPLETED", False)
    error = {"code": "no_text", "message": "No readable text was found."}
    failed = status(status="FAILED", embedding=None, parsed_json={"error": error})
    assert (failed["status"], failed["error"], failed["ready_to_match"]) == ("FAILED", error, False)


@pytest.mark.parametrize(
    "data, name, code",
    [
        (b"", "cv.pdf", "empty_file"),
        (b"just text", "cv.txt", "unsupported_type"),
        (b"MZ\x90\x00 program", "cv.pdf", "unsupported_type"),  # A program renamed to .pdf
        (b"PK\x03\x04 not a document", "cv.docx", "unsupported_type"),
        (b"%PDF-1.7" + b"0" * 5 * 1024 * 1024, "cv.pdf", "file_too_large"),
    ],
)
def test_unusable_files_are_rejected(api, tmp_path, data, name, code):
    response = upload(api, data, name)
    assert response.status_code == 400
    assert response.json()["code"] == code
    assert not Resume.objects.exists()
    assert not [path for path in tmp_path.rglob("*") if path.is_file()]


def test_upload_needs_a_file(api):
    assert "file" in api.post("/api/v1/resumes/", {}, format="multipart").json()
    assert api.post("/api/v1/resumes/", {"file": "x"}, format="json").status_code == 415


def test_uploads_are_limited_per_user_but_reading_is_not(api, other_api, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"resume_upload": "1/hour"})
    assert [upload(api).status_code for _ in range(2)] == [201, 429]
    assert upload(other_api).status_code == 201
    assert api.get("/api/v1/resumes/").status_code == 200


def test_uploaded_files_are_not_served(api):
    upload(api)
    path = Resume.objects.get().storage_url.replace("\\", "/")
    assert default_storage.exists(path)
    for url in (f"/media/{path}", f"/{path}"):
        assert api.get(url).status_code == 404


def test_lists_are_paged_newest_first(api, users):
    ids = [str(make_resume(users[0], file_name=f"{n}.pdf").pk) for n in range(23)]
    first = api.get("/api/v1/resumes/").json()
    assert (first["count"], len(first["results"])) == (23, 20)
    second = api.get("/api/v1/resumes/?page=2").json()
    assert [r["id"] for r in first["results"] + second["results"]] == ids[::-1]
    assert len(api.get("/api/v1/resumes/?page_size=5").json()["results"]) == 5
    assert api.get("/api/v1/resumes/?page=9").status_code == 404


# --- Jobs ---------------------------------------------------------------------


def test_submit_and_read_a_job(admin_api, queued, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = admin_api.post(
            "/api/v1/admin/jobs/", {"title": "Backend Developer", "text": JOB_TEXT, "company": "Northwind"}, format="json")
    assert response.status_code == 201
    body = response.json()
    assert queued == [body["id"]]
    assert (body["status"], body["company"], body["location"]) == ("PENDING", "Northwind", None)
    detail = admin_api.get(f"/api/v1/jobs/{body['id']}/").json()
    assert detail["text"].startswith("About us")
    assert (detail["minimum_years"], detail["requirements"]) == (None, [])


def test_job_detail_groups_alternatives(api, users):
    postgres, mysql, python = (
        Skill.objects.create(name=name, canonical_name=name) for name in ("PostgreSQL", "MySQL", "Python"))
    job = make_job(users[0], min_years_experience=3, parsed_requirements={
        "skills": [{"skill_id": str(python.pk), "source": "Python is a plus", "assumed": False}],
        "alternatives": [{"skill_ids": [str(postgres.pk), str(mysql.pk)], "source": "PostgreSQL or MySQL",
                          "is_required": True, "assumed": True}]})
    for skill in (postgres, mysql, python):
        JobSkill.objects.create(job_description=job, skill=skill, is_required=skill != python)
    body = api.get(f"/api/v1/jobs/{job.pk}/").json()
    assert body["minimum_years"] == 3
    assert body["requirements"] == [
        {"name": "PostgreSQL or MySQL", "options": ["PostgreSQL", "MySQL"], "is_required": True,
         "assumed_required": True, "source": "PostgreSQL or MySQL"},
        {"name": "Python", "options": ["Python"], "is_required": False, "assumed_required": False,
         "source": "Python is a plus"},
    ]
    assert "embedding" not in body


@pytest.mark.parametrize(
    "values, code",
    [
        ({"text": "too short"}, "too_short"),
        ({"text": "x" * 20_001}, "too_long"),
        ({"title": "x" * 201}, "title_too_long"),
        ({"company": "x" * 151}, "company_too_long"),
        ({"text": "https://jobs.example.com/123"}, "too_short"),  # Links are not opened.
    ],
)
def test_unusable_jobs_are_rejected(admin_api, values, code):
    response = admin_api.post("/api/v1/admin/jobs/", {"title": "Developer", "text": JOB_TEXT, **values}, format="json")
    assert response.status_code == 400
    assert response.json()["code"] == code
    assert not JobDescription.objects.exists()


def test_job_needs_title_and_text(admin_api):
    assert set(admin_api.post("/api/v1/admin/jobs/", {"title": " "}, format="json").json()) == {"title", "text"}


def test_job_status_and_queue_outage(api, admin_api, users, monkeypatch, django_capture_on_commit_callbacks):
    job = make_job(users[0], parsed_requirements=None)
    assert api.get(f"/api/v1/jobs/{job.pk}/status/").json() == {
        "id": str(job.pk), "status": "PENDING", "error": None, "ready_to_match": False}

    def unavailable(job_id):
        raise OperationalError("redis://secret-host is down")

    monkeypatch.setattr(analyze_job_task, "delay", unavailable)
    with django_capture_on_commit_callbacks(execute=True):
        created = admin_api.post("/api/v1/admin/jobs/", {"title": "Developer", "text": JOB_TEXT}, format="json").json()
    status = api.get(f"/api/v1/jobs/{created['id']}/status/")
    assert status.json()["status"] == "FAILED"
    assert status.json()["error"]["code"] == "queue_unavailable"
    assert "secret-host" not in status.content.decode()


def test_job_submissions_are_limited(admin_api, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"job_submit": "1/hour"})
    data = {"title": "Developer", "text": JOB_TEXT}
    assert [admin_api.post("/api/v1/admin/jobs/", data, format="json").status_code for _ in range(2)] == [201, 429]


# --- Matching -----------------------------------------------------------------


@pytest.fixture
def pair(users):
    """A resume with Python and a job asking for Python and Django."""
    python, django = (
        Skill.objects.create(name=n, canonical_name=n, category=c)
        for n, c in (("Python", "PROGRAMMING_LANGUAGE"), ("Django", "FRAMEWORK")))
    resume, job = make_resume(users[0]), make_job(users[0])
    ResumeSkill.objects.create(resume=resume, skill=python, source_context="Built with Python")
    for skill in (python, django):
        JobSkill.objects.create(job_description=job, skill=skill)
    return resume, job


def match_url(resume, job):
    return f"/api/v1/jobs/{job.pk}/match/{resume.pk}/"


def test_match_and_read_it_again(api, pair):
    resume, _ = pair
    url = match_url(*pair)
    missing = api.get(url)
    assert (missing.status_code, missing.json()["code"]) == (404, "match_not_found")

    created = api.post(url)
    assert created.status_code == 200
    body = created.json()
    assert body["overall_score"] == 50.0
    assert body["parts"]["technical"]["points"] == 50.0 and body["parts"]["technical"]["maximum"] == 100.0
    # Not assessed is null: neither -1 nor 0 may look like a real score.
    assert body["parts"]["soft"]["points"] is None and body["parts"]["experience"]["points"] is None
    assert [s["skill"] for s in body["matched_skills"]] == ["Python"]
    assert body["matched_skills"][0]["resume_source"] == "Built with Python"
    assert body["priorities"] == [{"skill": "Django", "is_required": True, "related_skills_held": []}]
    assert api.get(url).json() == body

    # Reading never recalculates; posting does.
    ResumeSkill.objects.create(resume=resume, skill=Skill.objects.get(name="Django"))
    assert api.get(url).json() == body
    assert api.post(url).json()["overall_score"] == 100.0
    assert api.get(url).json()["overall_score"] == 100.0
    assert MatchAnalysis.objects.count() == 1


def test_a_job_that_cannot_be_scored(api, users):
    url = match_url(make_resume(users[0]), make_job(users[0], min_years_experience=1))
    for body in (api.post(url).json(), api.get(url).json()):
        assert body["overall_score"] is None
        assert {part["points"] for part in body["parts"].values()} == {None}
        assert "No score" in body["notes"][0]
        assert "-1" not in json.dumps(body["parts"])


@pytest.mark.parametrize(
    "resume, job, code",
    [
        ({"status": "PROCESSING", "embedding": None}, {}, "resume_processing"),
        ({"embedding": None}, {}, "resume_processing"),
        ({"status": "FAILED", "embedding": None}, {}, "resume_failed"),
        ({}, {"parsed_requirements": None}, "job_processing"),
        ({}, {"parsed_requirements": {"error": {"code": "x", "message": "x"}}}, "job_failed"),
    ],
)
def test_unfinished_items_cannot_be_matched(api, users, resume, job, code):
    response = api.post(match_url(make_resume(users[0], **resume), make_job(users[0], **job)))
    assert (response.status_code, response.json()["code"]) == (409, code)


def test_match_list_has_scores_and_gaps(api, other_api, pair, django_assert_num_queries):
    resume, job = pair
    api.post(match_url(*pair))
    unscored = make_job(resume.user, title="Baker", company="Kite Bakery")
    api.post(match_url(resume, unscored))
    # One query to count and one for the page, however many matches there are.
    with django_assert_num_queries(2):
        body = api.get("/api/v1/matches/").json()
    assert body["count"] == 2
    baker, developer = body["results"]
    assert (baker["job_title"], baker["company"], baker["overall_score"], baker["gaps"]) == (
        "Baker", "Kite Bakery", None, [])
    assert developer["resume_id"] == str(resume.pk) and developer["job_id"] == str(job.pk)
    assert (developer["resume_name"], developer["overall_score"]) == ("cv.pdf", 50.0)
    assert developer["parts"]["technical"]["points"] == 50.0 and developer["parts"]["soft"]["points"] is None
    assert developer["gaps"] == [{
        "skill": "Django", "options": ["Django"], "category": "FRAMEWORK", "is_required": True,
        "related_skills_held": []}]
    assert other_api.get("/api/v1/matches/").json()["count"] == 0


def test_a_repeated_match_moves_to_the_top_of_the_list(api, pair):
    api.post(match_url(*pair))
    second = make_job(pair[0].user, title="Second")
    api.post(match_url(pair[0], second))
    api.post(match_url(*pair))
    titles = [row["job_title"] for row in api.get("/api/v1/matches/").json()["results"]]
    assert titles == ["Developer", "Second"]
    assert len(api.get("/api/v1/matches/?page_size=1").json()["results"]) == 1


# --- Deleting -----------------------------------------------------------------


@pytest.mark.parametrize("index, path", [(0, "resumes"), (1, "jobs")])
def test_deleted_items_disappear_everywhere(api, pair, index, path):
    url = match_url(*pair)
    api.post(url)
    item = pair[index]
    assert api.delete(f"/api/v1/{path}/{item.pk}/").status_code == 204
    assert api.get(f"/api/v1/{path}/").json()["count"] == 0
    for suffix in ("", "status/"):
        assert api.get(f"/api/v1/{path}/{item.pk}/{suffix}").status_code == 404
    assert api.delete(f"/api/v1/{path}/{item.pk}/").status_code == 404
    assert api.post(url).status_code == 404
    assert api.get(url).status_code == 404
    assert api.get("/api/v1/matches/").json()["count"] == 0
    assert not type(item).objects.filter(pk=item.pk).exists()
    assert not MatchAnalysis.objects.exists()


def test_deleting_removes_the_uploaded_file(api, django_capture_on_commit_callbacks):
    resume_id = upload(api).json()["id"]
    path = Resume.objects.get().storage_url
    with django_capture_on_commit_callbacks(execute=True):
        api.delete(f"/api/v1/resumes/{resume_id}/")
    assert not default_storage.exists(path)


def test_a_resume_deleted_while_queued_is_not_processed(api):
    resume_id = upload(api).json()["id"]
    api.delete(f"/api/v1/resumes/{resume_id}/")
    process_resume(resume_id)
    assert not Resume.objects.exists()


# --- Documentation ------------------------------------------------------------


def test_schema_and_docs_are_public():
    schema = APIClient().get("/api/schema/?format=json").json()
    assert schema["components"]["securitySchemes"]["jwtAuth"]["scheme"] == "bearer"
    upload_body = schema["paths"]["/api/v1/resumes/"]["post"]["requestBody"]["content"]
    assert list(upload_body) == ["multipart/form-data"]
    file_schema = schema["components"]["schemas"]["ResumeUploadRequest"]["properties"]["file"]
    assert file_schema["format"] == "binary"
    assert "security" not in schema["paths"]["/api/v1/auth/token"]["post"]
    descriptions = [op.get("description", "") for path in schema["paths"].values() for op in path.values()]
    assert not [text for text in descriptions if "throttle_scope" in text or "caller's own" in text]
    assert APIClient().get("/api/docs/").status_code == 200


def test_login_is_required_by_default():
    assert django_settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] == (
        "rest_framework.permissions.IsAuthenticated",)
