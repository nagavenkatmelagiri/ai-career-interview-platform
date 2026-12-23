from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

from ai.embeddings.config import EMBEDDING_DIMENSION
from apps.jobs.models import JobDescription, JobSkill
from apps.matching.models import MatchAnalysis
from apps.matching.services import NOT_ASSESSED, MatchError, match_resume_to_job
from apps.resumes.models import Resume, ResumeSkill
from apps.skills.models import Skill

pytestmark = pytest.mark.django_db


def vector(x, y=0.0):
    return [x, y] + [0.0] * (EMBEDDING_DIMENSION - 2)


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="owner")


@pytest.fixture
def skills():
    data = {
        "Django": ("FRAMEWORK", vector(1.0)),
        "Flask": ("FRAMEWORK", vector(0.8, 0.6)),  # Similarity to Django: 0.8
        "React": ("FRAMEWORK", vector(-0.6, 0.8)),  # Unlike Django and Flask
        "Python": ("PROGRAMMING_LANGUAGE", vector(1.0)),  # Close to Django, but another category
        "C": ("PROGRAMMING_LANGUAGE", vector(1.0)),
        "Teamwork": ("SOFT_SKILL", vector(1.0)),
        "Leadership": ("SOFT_SKILL", vector(1.0)),
    }
    return {
        name: Skill.objects.create(name=name, canonical_name=name, category=category, embedding=embedding)
        for name, (category, embedding) in data.items()
    }


@pytest.fixture
def make(user, skills):
    def _make(held=(), required=(), preferred=(), years=0, months=None, owner=user, **job_values):
        resume = Resume.objects.create(
            user=user, file_name="cv.pdf", storage_url="x", file_size_bytes=1, mime_type="application/pdf",
            status="COMPLETED", embedding=vector(1.0), parsed_json={"total_experience_months": months or 0})
        job = JobDescription.objects.create(**{
            "user": owner, "title": "Developer", "raw_text": "x", "embedding": vector(0.6, 0.8),
            "min_years_experience": years,
            "parsed_requirements": {"skills": [
                {"skill_id": str(skills[name].pk), "source": f"Needs {name}", "assumed": name == "Django"}
                for name in (*required, *preferred)]},
            **job_values})
        for name in held:
            ResumeSkill.objects.create(resume=resume, skill=skills[name], source_context=f"Used {name}")
        for name in (*required, *preferred):
            JobSkill.objects.create(job_description=job, skill=skills[name], is_required=name in required)
        return resume, job

    return _make


def names(entries):
    return [entry["skill"] for entry in entries]


def test_full_report(user, make):
    resume, job = make(
        held=["Python", "Flask", "Teamwork"], required=["Python", "Django"], preferred=["React"],
        years=4, months=36)
    JobSkill.objects.create(job_description=job, skill=Skill.objects.get(name="Teamwork"))
    JobSkill.objects.filter(skill__name="Python").update(minimum_years=3)

    report = match_resume_to_job(user, resume.pk, job.pk)

    # Technical: 1 of (1 + 1 + 0.5) = 0.4, x 65 = 26. Experience: 36/48 x 25 = 18.75. Soft: 10.
    assert {name: part["points"] for name, part in report["parts"].items()} == {
        "technical": "26.00", "experience": "18.75", "soft": "10.00"}
    assert report["overall_score"] == "54.75"
    [python, teamwork] = report["matched_skills"]
    assert python["skill"] == "Python" and teamwork["skill"] == "Teamwork"
    assert (python["job_source"], python["resume_source"]) == ("Needs Python", "Used Python")
    assert python["years"] == "3 years asked for; not checked"
    [django] = report["related_skills"]
    assert django["related_skills_held"] == [{"skill": "Flask", "similarity": 0.8}]
    assert django["assumed_required"] and not python["assumed_required"]
    assert names(report["missing_skills"]) == ["React"]
    assert report["text_similarity"]["value"] == 0.6
    assert "does not affect the score" in report["text_similarity"]["note"]

    saved = MatchAnalysis.objects.get()
    assert str(saved.pk) == report["analysis_id"]
    assert saved.overall_score == Decimal("54.75")
    assert saved.hard_skill_score + saved.experience_score + saved.soft_skill_score == saved.overall_score
    assert saved.learning_roadmap["priorities"] == [
        {"skill": "Django", "is_required": True, "related_skills_held": ["Flask"]},
        {"skill": "React", "is_required": False, "related_skills_held": []},
    ]


def test_related_skills_earn_nothing(user, make):
    with_related = match_resume_to_job(user, *(x.pk for x in make(held=["Python", "Flask"], required=["Python", "Django"])))
    without = match_resume_to_job(user, *(x.pk for x in make(held=["Python"], required=["Python", "Django"])))
    assert names(with_related["related_skills"]) == names(without["missing_skills"]) == ["Django"]
    assert with_related["overall_score"] == without["overall_score"] == "50.00"


def with_choice(job, skills, *names, is_required=True):
    job.parsed_requirements["alternatives"] = [{
        "skill_ids": [str(skills[name].pk) for name in names], "source": " or ".join(names),
        "is_required": is_required, "assumed": False}]
    job.save()


def test_a_choice_counts_once_and_says_what_met_it(user, make, skills):
    resume, job = make(held=["Python"], required=["Python", "C", "Django"])
    with_choice(job, skills, "C", "Python")
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["overall_score"] == "50.00"
    [choice] = report["matched_skills"]
    assert (choice["skill"], choice["options"], choice["met_by"]) == ("C or Python", ["C", "Python"], ["Python"])
    assert (choice["job_source"], choice["resume_source"]) == ("C or Python", "Used Python")


def test_an_unmet_choice_is_one_gap(user, make, skills):
    resume, job = make(held=["Python", "Flask"], required=["Python", "Django", "React"])
    with_choice(job, skills, "Django", "React")
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["overall_score"] == "50.00"
    assert names(report["related_skills"]) == ["Django or React"] and report["missing_skills"] == []
    assert [gap["skill"] for gap in report["priorities"]] == ["Django or React"]


def test_removed_and_edited_options_change_the_choice(user, make, skills):
    resume, job = make(held=["Python"], required=["C", "Python", "Django"])
    with_choice(job, skills, "C", "Python")
    JobSkill.objects.filter(skill__name="Python").update(is_deleted=True)
    assert names(match_resume_to_job(user, resume.pk, job.pk)["missing_skills"]) == ["C", "Django"]
    JobSkill.objects.filter(skill__name="C").update(is_required=False)
    [_, c] = match_resume_to_job(user, resume.pk, job.pk)["missing_skills"]
    assert (c["skill"], c["is_required"]) == ("C", False)
    JobSkill.objects.filter(skill__name="C").update(is_deleted=True)
    assert names(match_resume_to_job(user, resume.pk, job.pk)["missing_skills"]) == ["Django"]


def test_jobs_analyzed_before_choices_existed_count_each_skill(user, make):
    resume, job = make(held=["Python"], required=["Python", "C"])
    assert "alternatives" not in job.parsed_requirements
    assert match_resume_to_job(user, resume.pk, job.pk)["overall_score"] == "50.00"


def test_soft_and_one_letter_skills_are_never_related(user, make):
    resume, job = make(held=["Teamwork", "Python"], required=["Leadership", "C"])
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["related_skills"] == []
    assert names(report["missing_skills"]) == ["C", "Leadership"]


def test_unassessed_parts_are_labelled_and_never_stored_as_zero(user, make):
    resume, job = make(held=["Python"], required=["Python"])
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["overall_score"] == "100.00"
    for part in ("experience", "soft"):
        assert report["parts"][part]["points"] == "not assessed"
        assert report["parts"][part]["explanation"].startswith("Not assessed:")
    saved = MatchAnalysis.objects.get()
    assert saved.experience_score == saved.soft_skill_score == NOT_ASSESSED == -1


@pytest.mark.parametrize("required", [[], ["Teamwork"]])
def test_no_technical_skills_gives_no_score(user, make, required):
    resume, job = make(held=["Teamwork"], required=required, years=1, months=120)
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["overall_score"] == "not assessed"
    assert any("No score" in note for note in report["notes"])
    assert MatchAnalysis.objects.get().overall_score == NOT_ASSESSED


def test_unreadable_experience_is_reported(user, make):
    resume, job = make(held=["Python"], required=["Python"], years=5, months=None)
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["parts"]["experience"]["points"] == "not assessed"
    assert any("could not be read" in note and "other parts only" in note for note in report["notes"])


@pytest.mark.parametrize("parsed, years, score, experience, note", [
    # Technical 65 and experience 25 share 100 points: 65 / 90 = 72.22 and 0 of 27.78.
    ({"sections": {"skills": "Python"}}, 5, "72.22", "0.00", "counts as zero"),
    ({"sections": {"skills": "Python", "experience": "Kite tester"}}, 5, "100.00", "not assessed", "could not be read"),
    ({"sections": {"skills": "Python"}}, 0, "100.00", "not assessed", None),
    # Without headings, or in a stored result without sections, nobody can tell.
    ({"sections": {"header": "Plain text"}}, 5, "100.00", "not assessed", "could not be read"),
    ({}, 5, "100.00", "not assessed", "could not be read"),
])
def test_unlisted_and_unreadable_experience(user, make, parsed, years, score, experience, note):
    resume, job = make(held=["Python"], required=["Python"], years=years, months=None)
    resume.parsed_json = parsed
    resume.save()
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert report["overall_score"] == score
    assert report["parts"]["experience"]["points"] == experience
    assert [note in text for text in report["notes"]] == ([True] if note else [])


def test_removed_skills_are_respected(user, make):
    resume, job = make(held=["Python", "Django"], required=["Python", "Django", "React"])
    ResumeSkill.objects.filter(skill__name="Django").update(is_deleted=True)
    JobSkill.objects.filter(skill__name="React").update(is_deleted=True)
    report = match_resume_to_job(user, resume.pk, job.pk)
    assert names(report["matched_skills"]) == ["Python"]
    assert names(report["missing_skills"]) == ["Django"]
    assert report["overall_score"] == "50.00"


def test_repeat_match_updates_one_row(user, make, skills):
    resume, job = make(held=["Python"], required=["Python", "React"])
    first = match_resume_to_job(user, resume.pk, job.pk)
    ResumeSkill.objects.create(resume=resume, skill=skills["React"])
    second = match_resume_to_job(user, resume.pk, job.pk)
    assert (first["overall_score"], second["overall_score"]) == ("50.00", "100.00")
    assert first["analysis_id"] == second["analysis_id"]
    assert MatchAnalysis.objects.get().overall_score == 100

    MatchAnalysis.objects.update(is_deleted=True)
    assert match_resume_to_job(user, resume.pk, job.pk)["analysis_id"] != first["analysis_id"]


def test_only_the_owner_can_match(user, make):
    other = get_user_model().objects.create_user(username="other")
    resume, job = make(held=["Python"], required=["Python"])
    _, others_job = make(required=["Python"], owner=other)
    _, ownerless_job = make(required=["Python"], owner=None)
    attempts = [
        (other, resume, job), (user, resume, others_job), (other, resume, others_job),
        (user, resume, ownerless_job), (None, resume, ownerless_job), (AnonymousUser(), resume, ownerless_job),
    ]
    for who, their_resume, their_job in attempts:
        with pytest.raises(MatchError) as error:
            match_resume_to_job(who, their_resume.pk, their_job.pk)
        assert error.value.code == "not_found"  # The same answer whether or not it exists.
    assert not MatchAnalysis.objects.exists()


def test_deleted_and_unfinished_records_cannot_be_matched(user, make):
    def code(resume, job):
        with pytest.raises(MatchError) as error:
            match_resume_to_job(user, resume.pk, job.pk)
        return error.value.code

    resume, job = make(required=["Python"])
    _, pending = make(required=["Python"], parsed_requirements=None)
    _, failed = make(required=["Python"], parsed_requirements={"error": {"code": "x", "message": "x"}})
    _, deleted = make(required=["Python"], is_deleted=True)
    assert [code(resume, j) for j in (pending, failed, deleted)] == ["job_processing", "job_failed", "not_found"]
    Resume.objects.filter(pk=resume.pk).update(embedding=None)
    assert code(resume, job) == "resume_processing"
    Resume.objects.filter(pk=resume.pk).update(is_deleted=True)
    assert code(resume, job) == "not_found"
