import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

import pytest

from ai.jobs.requirements import read_requirements
from ai.parsing.clean import clean_text
from ai.skills.matcher import SkillMatcher, SkillTerms
from apps.skills.catalog import read_catalog

JOBS = Path(__file__).parent / "fixtures" / "jobs"


@pytest.fixture(scope="module")
def matcher():
    return SkillMatcher(
        SkillTerms(e["name"], e["name"], tuple(e["aliases"]), frozenset(e.get("ambiguous", [])))
        for e in read_catalog()
    )


@pytest.fixture
def read(matcher):
    return lambda text: read_requirements(clean_text(text), matcher)


@pytest.fixture
def needs(read):
    return lambda text: {skill.key: skill.need.value for skill in read(text).skills}


R, P, A = "required", "preferred", "assumed"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Python required, Docker preferred", {"Python": R, "Docker": P}),
        ("Python is required and Docker is preferred", {"Python": R, "Docker": P}),
        ("Must have Python; nice to have: Kubernetes, Helm", {"Python": R, "Kubernetes": P, "Helm": P}),
        ("Must have strong Python, but Docker is a plus", {"Python": R, "Docker": P}),
        ("Python (required), Docker (nice to have), Go", {"Python": R, "Docker": P, "Go": A}),
        ("Experience with Python and Django, Docker is a plus", {"Python": A, "Django": A, "Docker": P}),
        ("Docker, Kubernetes and Terraform are a plus", {"Docker": P, "Kubernetes": P, "Terraform": P}),
        ("Docker, Kubernetes preferred", {"Docker": P, "Kubernetes": P}),
        ("Bonus points for GraphQL or Redis", {"GraphQL": P, "Redis": P}),
        ("You will work with Python", {"Python": A}),
        ("Work in Agile teams as required using Jira", {"Agile": A, "Jira": A}),
    ],
)
def test_required_and_preferred_wording(needs, text, expected):
    assert needs(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("No Java experience needed. Python is a must.", {"Python": R}),
        ("No prior experience with Java required, Python is essential", {"Python": R}),
        ("You don't need to know Java, but Python is essential", {"Python": R}),
        ("Java is not required", {}),
        ("Java is not required but a plus", {"Java": P}),
        ("JavaScript (not Java)", {"JavaScript": A}),
        ("Use Python rather than Java", {"Python": A}),
    ],
)
def test_negated_skills_are_not_requirements(needs, text, expected):
    assert needs(text) == expected


def test_headings_decide_and_boilerplate_is_ignored(read):
    result = read(
        "About us\nWe love Java.\n\nRequirements\n• Python\n\nNice to have:\n• Docker\n\n"
        "Benefits\n• Free Scala lessons\n\nYour toolbox\n• Redis\nTechCo is an equal opportunity employer using Perl."
    )
    assert {s.key: s.need.value for s in result.skills} == {"Python": R, "Docker": P, "Redis": A}
    assert "Java" not in result.relevant_text and "Scala" not in result.relevant_text
    assert "Perl" not in result.relevant_text and "Redis" in result.relevant_text


def test_clearest_statement_wins_over_an_assumption(needs):
    assert needs("Work with Docker daily.\nNice to have: Docker") == {"Docker": P}
    assert needs("Nice to have: Docker\nDocker is mandatory.") == {"Docker": R}


def test_ambiguous_words_need_evidence(needs):
    assert needs("Go the extra mile, excel under pressure and rest well") == {}
    assert needs("Strong React skills\nProficient in Go\nExperience with Excel") == {
        "React": A, "Go": A, "Microsoft Excel": A}


@pytest.mark.parametrize(
    "text, years",
    [
        ("5+ years of experience", 5),
        ("3-5 years of experience", 3),
        ("3 to 5 yrs experience", 3),
        ("Minimum three years experience in backend development", 3),
        ("1.5 years of experience", "1.5"),
        ("We need 5 years of experience", 5),
        ("Experience: 4 years", 4),
        ("5 plus years of experience", 5),
        ("3 years experience with a Master's or 5 years experience with a Bachelor's", 3),
        ("0-2 years of experience", None),
        ("With over 20 years in business, we use Python", None),
        ("Our team has 25 years of combined experience", None),
        ("Founded 10 years ago", None),
        ("You must be 18 years old", None),
        ("99 years of experience", None),
        ("5+ years of experience preferred", None),
        ("2 year contract", None),
    ],
)
def test_minimum_years(read, text, years):
    assert read(text).minimum_years == (None if years is None else Decimal(years))


def test_years_for_single_skills(read):
    result = read("5+ years of software experience, including 2+ years with React\nPython (3+ years), Docker (1 year)")
    assert {s.key: s.minimum_years for s in result.skills} == {"React": 2, "Python": 3, "Docker": 1}
    assert result.minimum_years == 5
    result = read("3 years of Python, strong communication")
    assert {s.key: s.minimum_years for s in result.skills} == {"Python": 3, "Communication": None}
    assert result.minimum_years == 3


def test_backend_job(read):
    result = read((JOBS / "backend_developer.txt").read_text(encoding="utf-8"))
    assert {s.key: s.need.value for s in result.skills} == {
        "REST APIs": A, "Django": A,
        "Python": R, "PostgreSQL": R, "MySQL": R, "Docker": R, "Kubernetes": R, "Communication": R,
        "Redis": P, "FastAPI": P, "GraphQL": P,
    }
    assert result.minimum_years == 3
    assert result.minimum_years_source == "3+ years of experience in backend development"
    assert next(s for s in result.skills if s.key == "Python").source == "Strong Python skills"


def test_job_written_as_paragraphs(read):
    result = read((JOBS / "data_analyst.txt").read_text(encoding="utf-8"))
    assert {s.key: s.need.value for s in result.skills} == {
        "SQL": R, "Microsoft Excel": R, "Python": P, "Tableau": R, "Power BI": R, "Snowflake": P,
        "Communication": R, "Teamwork": A,
    }
    assert result.minimum_years == 2


@pytest.mark.parametrize("text", ["", "\n\n", "!!! ??? ...", "請注意"])
def test_empty_or_odd_text(read, text):
    result = read(text)
    assert result.skills == [] and result.minimum_years is None


@pytest.mark.parametrize(
    "unit", ["no ", "1 year ", "must ", "(Python, ", "a\n", "Python preferred, ", "1 to ", "not ", "- ", "years of "])
def test_hostile_text_is_read_quickly(read, unit):
    started = time.monotonic()
    read((unit * 20_000)[:20_000])
    assert time.monotonic() - started < 5


def test_ai_code_does_not_import_django():
    code = (
        "import sys, ai.jobs.requirements, ai.matching.scoring; "
        "sys.exit(any(m.split('.')[0] == 'django' for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
