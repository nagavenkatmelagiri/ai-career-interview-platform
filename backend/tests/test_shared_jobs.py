"""Jobs that administrators share with every user."""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.interviews.models import InterviewSession
from apps.jobs import services
from apps.jobs.models import JobDescription, JobSkill
from apps.jobs.services import JobStatus, analyze_job, job_status
from apps.jobs.tasks import analyze_job_task
from apps.matching.models import MatchAnalysis
from apps.resumes.models import Resume
from apps.skills.models import Skill
from core.deletion import erase_account
from tests.test_api import VECTOR, make_job, make_resume
from tests.test_security import client_for

pytestmark = pytest.mark.django_db
ADMIN_JOBS = "/api/v1/admin/jobs/"
TEXT = "We need Python and Django developers who enjoy working together."


@pytest.fixture(autouse=True)
def queued(monkeypatch):
    calls = []
    monkeypatch.setattr(analyze_job_task, "delay", calls.append)
    monkeypatch.setattr(services, "embed_document", lambda text: VECTOR)
    for name in ("Python", "Django", "Ruby"):
        Skill.objects.create(name=name, canonical_name=name)
    return calls


@pytest.fixture
def admin():
    return get_user_model().objects.create_superuser(username="admin@example.com", email="admin@example.com")


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="asha@example.com")


@pytest.fixture
def commit(django_capture_on_commit_callbacks):
    return lambda: django_capture_on_commit_callbacks(execute=True)


def shared(admin, visibility="OPEN", **values):
    return make_job(admin, visibility=visibility, **values)


def ids(client, path="/api/v1/jobs/"):
    return {job["id"] for job in client.get(path).json()["results"]}


def start(client, resume, job):
    return client.post("/api/v1/interviews/", {
        "resume_id": resume.pk, "job_id": job.pk, "interview_type": "BEHAVIORAL", "question_count": 3})


# --- Who may do what ----------------------------------------------------------


def test_only_administrators_reach_the_admin_endpoints(admin, user):
    job = shared(admin)
    recruiter = get_user_model().objects.create_user(username="r@example.com", role="ADMIN")  # A label, not a right.
    for person in (user, recruiter):
        client = client_for(person)
        for method, path in (("get", ADMIN_JOBS), ("post", ADMIN_JOBS), ("get", f"{ADMIN_JOBS}{job.pk}/"),
                             ("patch", f"{ADMIN_JOBS}{job.pk}/"), ("delete", f"{ADMIN_JOBS}{job.pk}/")):
            assert getattr(client, method)(path, {"title": "Mine"}).status_code == 403, (method, path)
        assert client.get("/api/v1/auth/me").json()["is_admin"] is False
    job.refresh_from_db()
    assert job.title == "Developer"
    assert client_for(admin).get("/api/v1/auth/me").json()["is_admin"] is True


def test_losing_the_admin_right_works_at_once(admin):
    client = client_for(admin)
    assert client.get(ADMIN_JOBS).status_code == 200
    get_user_model().objects.update(is_staff=False)
    assert client.get(ADMIN_JOBS).status_code == 403


def test_users_cannot_add_or_delete_shared_jobs(admin, user):
    job, client = shared(admin), client_for(user)
    assert client.post("/api/v1/jobs/", {"title": "Developer", "text": TEXT}).status_code == 405
    assert client.delete(f"/api/v1/jobs/{job.pk}/").status_code == 404
    assert client_for(admin).delete(f"/api/v1/jobs/{job.pk}/").status_code == 404  # There is one way to do it.
    assert JobDescription.objects.count() == 1


def test_everyone_sees_open_jobs_and_nobody_sees_private_ones(admin, user):
    opened, closed, mine = shared(admin), shared(admin, "CLOSED"), make_job(user)
    client = client_for(user)
    assert ids(client) == {str(opened.pk), str(mine.pk)}
    assert client.get(f"/api/v1/jobs/{opened.pk}/").json()["is_shared"] is True
    assert client.get(f"/api/v1/jobs/{mine.pk}/").json()["is_shared"] is False
    assert client.get(f"/api/v1/jobs/{closed.pk}/").status_code == 404
    assert client.get(f"/api/v1/jobs/{closed.pk}/status/").status_code == 404

    boss = client_for(admin)
    assert ids(boss, ADMIN_JOBS) == {str(opened.pk), str(closed.pk)}
    assert boss.get(f"{ADMIN_JOBS}{mine.pk}/").status_code == 404
    assert ids(boss) == {str(opened.pk)}


# --- Using a shared job -------------------------------------------------------


def test_two_people_use_one_job_without_seeing_each_other(admin, user):
    other = get_user_model().objects.create_user(username="ben@example.com")
    job = shared(admin)
    for person in (user, other):
        client, resume = client_for(person), make_resume(person)
        assert client.post(f"/api/v1/jobs/{job.pk}/match/{resume.pk}/").status_code == 200
        assert start(client, resume, job).status_code == 201
    for person in (user, other):
        client = client_for(person)
        assert client.get("/api/v1/matches/").json()["count"] == 1
        assert client.get("/api/v1/interviews/").json()["count"] == 1
    theirs = Resume.objects.get(user=other)
    assert client_for(user).get(f"/api/v1/jobs/{job.pk}/match/{theirs.pk}/").status_code == 404


def test_a_closed_job_keeps_old_reports_but_starts_nothing_new(admin, user):
    job, resume, client = shared(admin), make_resume(user), client_for(user)
    path = f"/api/v1/jobs/{job.pk}/match/{resume.pk}/"
    assert client.post(path).status_code == 200
    closed = client_for(admin).patch(f"{ADMIN_JOBS}{job.pk}/", {"is_open": False}, format="json").json()
    assert (closed["is_open"], closed["status"]) == (False, "COMPLETED")

    assert ids(client) == set()
    assert client.get(f"/api/v1/jobs/{job.pk}/").json()["is_open"] is False
    assert client.get(path).status_code == 200
    for response in (client.post(path), start(client, resume, job)):
        assert (response.status_code, response.json()["code"]) == (409, "job_closed")
    # A person who never used it cannot find it, or learn that it exists.
    other = get_user_model().objects.create_user(username="ben@example.com")
    response = client_for(other).post(f"/api/v1/jobs/{job.pk}/match/{make_resume(other).pk}/")
    assert (response.status_code, response.json()["code"]) == (404, "not_found")


# --- Adding and changing ------------------------------------------------------


def test_a_new_job_is_open_unless_told_otherwise(admin, user, queued, commit):
    client = client_for(admin)
    with commit():
        first = client.post(ADMIN_JOBS, {"title": "Developer", "text": TEXT}, format="json").json()
        hidden = client.post(ADMIN_JOBS, {"title": "Tester", "text": TEXT, "is_open": False}, format="json").json()
    assert (first["is_open"], hidden["is_open"]) == (True, False)
    assert queued == [first["id"], hidden["id"]]
    assert ids(client_for(user)) == set()  # Not until the analysis is complete.
    analyze_job(first["id"])
    analyze_job(hidden["id"])
    assert ids(client_for(user)) == {first["id"]}


@pytest.mark.parametrize("parsed", [None, {}, {"error": {"code": "internal_error", "message": "x"}}])
def test_users_are_not_offered_an_unfinished_job_but_the_admin_is(admin, user, parsed):
    job = shared(admin, parsed_requirements=parsed)
    assert ids(client_for(user)) == set()
    assert ids(client_for(admin), ADMIN_JOBS) == {str(job.pk)}


def test_new_text_is_read_again_and_other_changes_are_not(admin, queued, commit):
    client = client_for(admin)
    job = shared(admin, raw_text=TEXT, parsed_requirements=None)
    analyze_job(job.pk)
    assert set(job.job_skills.values_list("skill__name", flat=True)) == {"Python", "Django"}
    path = f"{ADMIN_JOBS}{job.pk}/"

    with commit():
        body = client.patch(path, {"company": "Northwind", "location": ""}, format="json").json()
    assert (body["company"], body["location"], body["status"], queued) == ("Northwind", None, "COMPLETED", [])

    with commit():
        body = client.patch(path, {"text": "We need Ruby developers who enjoy working together as a team."}, format="json").json()
    assert (body["status"], body["requirements"], queued) == ("PENDING", [], [str(job.pk)])
    analyze_job(job.pk)
    assert set(job.job_skills.values_list("skill__name", flat=True)) == {"Ruby"}


def test_unusable_changes_are_refused_and_nothing_is_saved(admin):
    job = shared(admin, raw_text=TEXT)
    for change, code in (({"text": "short"}, "too_short"), ({"company": "x" * 151}, "company_too_long")):
        response = client_for(admin).patch(f"{ADMIN_JOBS}{job.pk}/", {**change, "is_open": False}, format="json")
        assert (response.status_code, response.json()["code"]) == (400, code)
    job.refresh_from_db()
    assert (job.raw_text, job.visibility) == (TEXT, "OPEN")


@pytest.mark.parametrize("state", ["failed", "stalled", "running"])
def test_saving_a_job_that_was_never_finished_tries_again(admin, queued, commit, state):
    error = {"error": {"code": "internal_error", "message": "x"}}
    job = shared(admin, raw_text=TEXT, parsed_requirements=error if state == "failed" else None)
    if state == "stalled":
        JobDescription.objects.update(updated_at=timezone.now() - timedelta(minutes=16))
    with commit():
        body = client_for(admin).patch(f"{ADMIN_JOBS}{job.pk}/", {}, format="json").json()
    assert body["status"] == "PENDING"
    assert queued == ([] if state == "running" else [str(job.pk)])


@pytest.mark.parametrize("outcome", ["success", "error"])
def test_an_edit_during_the_analysis_wins(admin, monkeypatch, outcome):
    job = shared(admin, raw_text=TEXT, parsed_requirements=None)

    def edit_meanwhile(text):
        services.update_shared_job(job.pk, text="We need Ruby developers who enjoy working together as a team.")
        if outcome == "error":
            raise RuntimeError("the old try failed")
        return VECTOR

    with monkeypatch.context() as patch:
        patch.setattr(services, "embed_document", edit_meanwhile)
        if outcome == "error":
            with pytest.raises(RuntimeError):
                analyze_job(job.pk)
        else:
            analyze_job(job.pk)
    job.refresh_from_db()
    assert job_status(job) is JobStatus.PENDING and not JobSkill.objects.exists()


# --- Deleting -----------------------------------------------------------------


def test_only_an_unused_job_can_be_deleted(admin, user):
    unused, compared, practised = (shared(admin) for _ in range(3))
    resume, client = make_resume(user), client_for(user)
    assert client.post(f"/api/v1/jobs/{compared.pk}/match/{resume.pk}/").status_code == 200
    assert start(client, resume, practised).status_code == 201

    boss = client_for(admin)
    assert boss.delete(f"{ADMIN_JOBS}{unused.pk}/").status_code == 204
    assert boss.delete(f"{ADMIN_JOBS}{unused.pk}/").status_code == 404
    for job in (compared, practised):
        response = boss.delete(f"{ADMIN_JOBS}{job.pk}/")
        assert (response.status_code, response.json()["code"]) == (409, "job_in_use")
    assert (JobDescription.objects.count(), MatchAnalysis.objects.count(), InterviewSession.objects.count()) == (2, 1, 1)


def test_shared_jobs_outlive_the_administrators_account(admin, user):
    job, resume = shared(admin), make_resume(user)
    make_job(admin)  # A private one, from before.
    client = client_for(user)
    path = f"/api/v1/jobs/{job.pk}/match/{resume.pk}/"
    client.post(path)
    erase_account(admin)
    assert list(JobDescription.objects.values_list("pk", "user")) == [(job.pk, None)]
    assert ids(client) == {str(job.pk)}
    assert client.get(path).status_code == 200
    successor = get_user_model().objects.create_superuser(username="next@example.com", email="next@example.com")
    assert ids(client_for(successor), ADMIN_JOBS) == {str(job.pk)}


def test_deleting_a_user_leaves_the_shared_job_alone(admin, user):
    job = shared(admin)
    client_for(user).post(f"/api/v1/jobs/{job.pk}/match/{make_resume(user).pk}/")
    erase_account(user)
    assert JobDescription.objects.filter(pk=job.pk).exists() and not MatchAnalysis.objects.exists()
