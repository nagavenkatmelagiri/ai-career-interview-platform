"""Open jobs ranked for one resume."""
import pytest
from django.contrib.auth import get_user_model

from apps.jobs.models import JobSkill
from apps.matching.models import MatchAnalysis
from apps.resumes.models import ResumeSkill
from apps.skills.models import Skill
from tests.test_api import make_job, make_resume, match_url
from tests.test_security import client_for

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="asha@example.com")


@pytest.fixture
def client(user):
    return client_for(user)


@pytest.fixture
def skills():
    categories = {"Teamwork": "SOFT_SKILL"}
    return {
        name: Skill.objects.create(name=name, canonical_name=name, category=categories.get(name, "FRAMEWORK"))
        for name in ("Python", "Django", "Redis", "MySQL", "Teamwork")}


@pytest.fixture
def resume(user, skills):
    resume = make_resume(user)
    for name in ("Python", "Django", "Teamwork"):
        ResumeSkill.objects.create(resume=resume, skill=skills[name])
    return resume


@pytest.fixture
def add_job(skills):
    admin = get_user_model().objects.create_superuser(username="admin@example.com", email="admin@example.com")

    def _add(title, required=(), preferred=(), **values):
        job = make_job(admin, **{"title": title, "visibility": "OPEN", **values})
        for name in (*required, *preferred):
            JobSkill.objects.create(job_description=job, skill=skills[name], is_required=name in required)
        return job

    return _add


def suggested(client, resume):
    response = client.get(f"/api/v1/resumes/{resume.pk}/suggested-jobs/")
    assert response.status_code == 200, response.json()
    return response.json()


def test_open_jobs_are_ranked_with_reasons_and_nothing_is_saved(client, resume, add_job):
    add_job("Half", required=["Python", "Redis"], preferred=["MySQL"], company="Kite Co", location="Pune")
    best = add_job("Best", required=["Python", "Django"], min_years_experience=1)
    body = suggested(client, resume)
    assert [job["title"] for job in body["results"]] == ["Best", "Half"]
    first, second = body["results"]
    assert (first["job_id"], first["overall_score"], first["missing_required"]) == (str(best.pk), 100.0, [])
    assert sorted(first["matched_skills"]) == ["Django", "Python"]
    assert first["experience"] == "The resume shows 2 years 0 months; the job asks for 1 years."
    # Python is 1 of 1 + 1 + 0.5. A preferred gap is not listed as required.
    assert (second["overall_score"], second["matched_skills"], second["missing_required"]) == (
        40.0, ["Python"], ["Redis"])
    assert (second["company"], second["location"]) == ("Kite Co", "Pune")
    assert not MatchAnalysis.objects.exists()


def test_a_suggestion_has_the_score_of_its_report(client, resume, add_job):
    jobs = [
        add_job("One", required=["Python", "Teamwork"], preferred=["Redis"], min_years_experience=4),
        add_job("Two", required=["Django", "MySQL"], min_years_experience=1),
        add_job("Three", preferred=["Python"])]
    scores = {job["job_id"]: job["overall_score"] for job in suggested(client, resume)["results"]}
    assert scores == {str(job.pk): client.post(match_url(resume, job)).json()["overall_score"] for job in jobs}


def test_only_suitable_open_jobs_are_suggested(client, user, resume, add_job, skills):
    add_job("Other skills", required=["Redis"], min_years_experience=1)
    add_job("Soft skill only", required=["Redis", "Teamwork"])
    add_job("No skills")
    add_job("Closed", required=["Python"], visibility="CLOSED")
    add_job("Private", required=["Python"], visibility="PRIVATE")
    add_job("Unfinished", required=["Python"], parsed_requirements=None)
    add_job("Failed", required=["Python"], parsed_requirements={"error": {"code": "x", "message": "x"}})
    add_job("Deleted", required=["Python"], is_deleted=True)
    own = make_job(user, title="My own", visibility="PRIVATE")
    JobSkill.objects.create(job_description=own, skill=skills["Python"])
    assert suggested(client, resume) == {"open_jobs": 3, "suitable_jobs": 0, "results": []}


def test_a_choice_is_met_by_any_option(client, resume, add_job, skills):
    ids = [str(skills[name].pk) for name in ("Django", "MySQL")]
    add_job("Choice", required=["Django", "MySQL"], parsed_requirements={"skills": [], "alternatives": [
        {"skill_ids": ids, "source": "Django or MySQL", "is_required": True, "assumed": False}]})
    [job] = suggested(client, resume)["results"]
    assert (job["overall_score"], job["matched_skills"], job["missing_required"]) == (100.0, ["Django"], [])


def test_a_removed_skill_does_not_count(client, resume, add_job):
    add_job("Python job", required=["Python"])
    ResumeSkill.objects.filter(skill__name="Python").update(is_deleted=True)
    assert suggested(client, resume)["suitable_jobs"] == 0


def test_ten_are_sent_and_queries_do_not_grow(client, resume, add_job, django_assert_num_queries):
    for number in range(12):
        add_job(f"Job {number:02}", required=["Python"])
    with django_assert_num_queries(5):  # The account, the resume, its skills, the jobs and their skills.
        body = suggested(client, resume)
    assert (body["open_jobs"], body["suitable_jobs"]) == (12, 12)
    assert [job["title"] for job in body["results"]] == [f"Job {number:02}" for number in range(10)]


@pytest.mark.parametrize("values, code", [
    ({"embedding": None}, "resume_processing"),
    ({"status": "FAILED", "embedding": None}, "resume_failed"),
])
def test_an_unfinished_resume_has_no_suggestions(client, user, values, code):
    response = client.get(f"/api/v1/resumes/{make_resume(user, **values).pk}/suggested-jobs/")
    assert (response.status_code, response.json()["code"]) == (409, code)


def test_a_deleted_resume_does_not_exist(client, user):
    response = client.get(f"/api/v1/resumes/{make_resume(user, is_deleted=True).pk}/suggested-jobs/")
    assert (response.status_code, response.json()["code"]) == (404, "not_found")
