"""Applying for shared jobs, and what administrators can then see."""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.applications.models import Application
from apps.interviews.models import InterviewSession
from apps.jobs.models import JobSkill
from apps.matching.models import MatchAnalysis
from apps.resumes.models import ResumeSkill
from apps.skills.models import Skill
from core.deletion import erase_account, erase_resume
from tests.test_api import make_job, make_resume, match_url
from tests.test_security import client_for

pytestmark = pytest.mark.django_db
MINE = "/api/v1/applications/"
ADMIN = "/api/v1/admin/applications/"


@pytest.fixture
def users():
    create = get_user_model().objects.create_user
    return [create(username=f"{name.lower()}@example.com", email=f"{name.lower()}@example.com", first_name=name,
                   email_verified_at=timezone.now())
            for name in ("Asha", "Ben")]


@pytest.fixture
def admin():
    return get_user_model().objects.create_superuser(username="admin@example.com", email="admin@example.com")


@pytest.fixture
def skills():
    return {name: Skill.objects.create(name=name, canonical_name=name) for name in ("Python", "Django", "Redis")}


@pytest.fixture
def job(admin, skills):
    """Requires Python and Django, and prefers Redis."""
    job = make_job(admin, visibility="OPEN", company="Kite Co")
    for name, skill in skills.items():
        JobSkill.objects.create(job_description=job, skill=skill, is_required=name != "Redis")
    return job


@pytest.fixture
def resumes(users, skills):
    """Asha's has Python. Ben's has Python and Django."""
    found = []
    for user, names in zip(users, (("Python",), ("Python", "Django")), strict=True):
        found.append(make_resume(user, file_name=f"{user.first_name}.pdf"))
        for name in names:
            ResumeSkill.objects.create(resume=found[-1], skill=skills[name], source_context=f"Used {name}")
    return found


def send(user, resume, job):
    return client_for(user).post(MINE, {"resume_id": resume.pk, "job_id": job.pk})


def finish_interview(resume, job, score, days_ago=0, status="COMPLETED"):
    return InterviewSession.objects.create(
        user=resume.user, resume=resume, job_description=job, status=status, technical_score=score,
        completed_at=timezone.now() - timedelta(days=days_ago) if status == "COMPLETED" else None)


# --- Applicants ---------------------------------------------------------------


def test_apply_see_the_status_and_withdraw(users, admin, resumes, job):
    client = client_for(users[0])
    created = send(users[0], resumes[0], job)
    assert created.status_code == 201
    body = created.json()
    assert (body["status"], body["job_title"], body["company"], body["resume_name"]) == (
        "APPLIED", "Developer", "Kite Co", "Asha.pdf")
    assert set(body) == {"id", "status", "resume_id", "resume_name", "job_id", "job_title", "company", "created_at"}
    # The score that the administrator sees has a report that the applicant can read.
    assert client.get(match_url(resumes[0], job)).json()["overall_score"] == 40.0

    client_for(admin).patch(f"{ADMIN}{body['id']}/", {"status": "SHORTLISTED"}, format="json")
    assert [row["status"] for row in client.get(MINE).json()["results"]] == ["SHORTLISTED"]
    assert client_for(users[1]).get(MINE).json()["count"] == 0

    assert client.delete(f"{MINE}{body['id']}/").status_code == 204
    assert client.get(MINE).json()["count"] == 0
    assert client_for(admin).get(f"{ADMIN}{body['id']}/").status_code == 404
    assert MatchAnalysis.objects.count() == 1  # The report stays.
    assert send(users[0], resumes[0], job).status_code == 201


def test_only_one_application_for_each_job(users, resumes, job):
    second = make_resume(users[0])
    assert send(users[0], resumes[0], job).status_code == 201
    for resume in (resumes[0], second):
        again = send(users[0], resume, job)
        assert (again.status_code, again.json()["code"]) == (409, "already_applied")
    assert MatchAnalysis.objects.count() == 1  # A refused application leaves nothing behind.
    with pytest.raises(IntegrityError), transaction.atomic():
        Application.objects.create(user=users[0], resume=second, job_description=job)


def test_who_and_what_can_apply(users, resumes, job):
    others = send(users[0], resumes[1], job)
    assert (others.status_code, others.json()["code"]) == (404, "not_found")
    own = send(users[0], resumes[0], make_job(users[0]))
    assert (own.status_code, own.json()["code"]) == (409, "not_shared")
    waiting = send(users[0], make_resume(users[0], embedding=None), job)
    assert (waiting.status_code, waiting.json()["code"]) == (409, "resume_processing")
    client_for(users[0]).post(match_url(resumes[0], job))
    job.visibility = "CLOSED"
    job.save()
    closed = send(users[0], resumes[0], job)
    assert (closed.status_code, closed.json()["code"]) == (409, "job_closed")
    assert send(users[1], resumes[1], job).status_code == 404  # Ben never used it, so for him it is gone.
    assert client_for(users[0]).post(MINE, {"resume_id": "x"}).status_code == 400
    assert not Application.objects.exists()


def test_applying_needs_a_confirmed_address(users, resumes, job):
    get_user_model().objects.update(email_verified_at=None)
    refused = send(users[0], resumes[0], job)
    assert (refused.status_code, refused.json()["code"]) == (409, "email_not_confirmed")
    assert not Application.objects.exists() and not MatchAnalysis.objects.exists()
    get_user_model().objects.update(email_verified_at=timezone.now())
    assert send(users[0], resumes[0], job).status_code == 201


def test_applying_is_rate_limited(users, resumes, job, monkeypatch):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"job_apply": "1/hour"})
    assert [send(users[0], resumes[0], job).status_code for _ in range(2)] == [201, 429]


def test_the_status_cannot_be_chosen_by_the_applicant(users, resumes, job):
    client = client_for(users[0])
    body = client.post(MINE, {"resume_id": resumes[0].pk, "job_id": job.pk, "status": "SHORTLISTED"}).json()
    assert body["status"] == "APPLIED"
    assert client.patch(f"{MINE}{body['id']}/", {"status": "SHORTLISTED"}, format="json").status_code == 405
    for method in ("get", "patch"):
        assert getattr(client, method)(f"{ADMIN}{body['id']}/", {}, format="json").status_code == 403
        assert getattr(APIClient(), method)(f"{ADMIN}{body['id']}/", {}, format="json").status_code == 401
    assert client.get(ADMIN).status_code == 403


# --- Administrators -----------------------------------------------------------


def test_applicants_of_a_job_are_listed_with_their_results(users, admin, resumes, job, django_assert_num_queries):
    other_job = make_job(admin, title="Tester", visibility="OPEN")
    for user, resume in zip(users, resumes, strict=True):
        assert send(user, resume, job).status_code == 201
    send(users[0], resumes[0], other_job)
    finish_interview(resumes[0], job, 80, days_ago=3)
    finish_interview(resumes[0], job, 55, days_ago=1)
    finish_interview(resumes[0], job, None, status="IN_PROGRESS")
    finish_interview(resumes[0], other_job, 99)
    finish_interview(resumes[1], job, None)  # Behavioural questions are not scored.

    client = client_for(admin)
    with django_assert_num_queries(3):  # The account, the count and the page.
        ben, asha = client.get(ADMIN, {"job": job.pk}).json()["results"]  # The best match first.
    assert (ben["name"], ben["email"], ben["resume_name"], ben["match_score"]) == ("Ben", "ben@example.com", "Ben.pdf", 80.0)
    assert (asha["match_score"], asha["interview_score"]) == (40.0, 55.0)  # The latest interview for this job.
    assert ben["interview_score"] is None and ben["interview_completed_at"] is not None

    newest = client.get(ADMIN).json()["results"]
    assert [row["job_title"] for row in newest] == ["Tester", "Developer", "Developer"]
    assert newest[0]["match_score"] is None  # Stored as -1, because that job names no skills.
    client.patch(f"{ADMIN}{ben['id']}/", {"status": "REJECTED"}, format="json")
    assert [row["name"] for row in client.get(ADMIN, {"status": "REJECTED"}).json()["results"]] == ["Ben"]
    assert client.get(ADMIN, {"job": "x"}).status_code == 400
    assert client.get(ADMIN, {"status": "HIRED"}).status_code == 400


def test_an_application_shows_the_resume_and_only_its_status_changes(users, admin, resumes, job):
    path = f"{ADMIN}{send(users[0], resumes[0], job).json()['id']}/"
    client = client_for(admin)
    body = client.get(path).json()
    assert body["resume"]["parsed_data"]["contact"] == {"name": "Priya"}
    assert [skill["skill"] for skill in body["resume"]["skills"]] == ["Python"]
    assert (body["matched_skills"], body["missing_required"]) == (["Python"], ["Django"])
    assert "secret-path" not in client.get(path).content.decode()

    changed = client.patch(path, {"status": "SHORTLISTED", "email": "x@example.com", "job_id": "x"}, format="json")
    assert changed.status_code == 200
    assert changed.json() == {**body, "status": "SHORTLISTED"}
    assert client.patch(path, {"status": "HIRED"}, format="json").status_code == 400
    assert client.patch(path, {"status": "APPLIED"}, format="json").json()["status"] == "APPLIED"  # A mistake can be undone.
    assert client.delete(path).status_code == 405


def test_a_change_after_a_withdrawal_creates_nothing(users, admin, resumes, job, monkeypatch):
    path = f"{ADMIN}{send(users[0], resumes[0], job).json()['id']}/"
    from apps.applications.serializers import ApplicantDetailSerializer
    check = ApplicantDetailSerializer.is_valid

    def withdraw_meanwhile(self, **options):
        Application.objects.all().delete()
        return check(self, **options)

    monkeypatch.setattr(ApplicantDetailSerializer, "is_valid", withdraw_meanwhile)
    assert client_for(admin).patch(path, {"status": "REJECTED"}, format="json").status_code == 404
    assert not Application.objects.exists()


def test_an_administrator_cannot_read_resumes_without_an_application(admin, resumes):
    assert client_for(admin).get(f"/api/v1/resumes/{resumes[0].pk}/").status_code == 404
    assert client_for(admin).get(ADMIN).json()["count"] == 0


# --- Deleting -----------------------------------------------------------------


def test_an_application_goes_with_its_resume_or_account(users, admin, resumes, job):
    for user, resume in zip(users, resumes, strict=True):
        send(user, resume, job)
    erase_resume(resumes[0])
    assert [row.user for row in Application.objects.all()] == [users[1]]
    erase_account(users[1])
    assert not Application.objects.exists()
    job.refresh_from_db()  # The shared job stays.


def test_a_job_with_applicants_is_not_deleted(users, admin, resumes, job):
    send(users[0], resumes[0], job)
    MatchAnalysis.objects.all().delete()
    response = client_for(admin).delete(f"/api/v1/admin/jobs/{job.pk}/")
    assert (response.status_code, response.json()["code"]) == (409, "job_in_use")
