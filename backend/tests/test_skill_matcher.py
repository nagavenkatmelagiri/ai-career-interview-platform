import subprocess
import sys
import time

import pytest

from ai.skills.matcher import MAX_CONTEXT_CHARS, SkillMatcher, SkillTerms
from apps.skills.catalog import read_catalog


@pytest.fixture(scope="module")
def matcher():
    return SkillMatcher(
        SkillTerms(e["name"], e["name"], tuple(e["aliases"]), frozenset(e.get("ambiguous", [])))
        for e in read_catalog()
    )


@pytest.fixture
def find(matcher):
    def _find(text, section="experience"):
        return [match.key for match in matcher.find({section: text})]

    return _find


@pytest.mark.parametrize(
    "text",
    [
        "I go the extra mile and rest on weekends",
        "Go the extra mile",
        "I excel at spring cleaning",
        "Joined in Spring 2022",
        "Agile and quick to react",
        "the REST of the team",
        "Raised Series C funding",
        "Led R&D and C-level talks",
        "J. R. Smith",
        "Worked hard. Net result was good",
        "Added 5 ml of water",
        "Go, Rust and Swift",  # Nothing certain nearby.
        "VB.NET, Three.js and my_python_x",
        "github.com/me/django-app, https://x.io/python and me@python.org",
    ],
)
def test_ordinary_words_are_not_skills(find, text):
    assert find(text) == []


@pytest.mark.parametrize(
    "text",
    [
        "Excel at building Python apps",
        "Go to market strategy with Python",
        "Express complex ideas in Python",
        "Joined in Spring 2022 using Python",
        "Series C startup using Python",
    ],
)
def test_a_nearby_skill_does_not_validate_an_ordinary_word(find, text):
    assert find(text) == ["Python"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Built services in Go with PostgreSQL", ["Go", "PostgreSQL"]),
        ("Python and R for analysis", ["Python", "R"]),
        ("Built a React frontend", ["React"]),
        ("Designed REST endpoints in Django", ["REST APIs", "Django"]),
        ("Used Rust, Go, Node, Express and MongoDB", ["Rust", "Go", "Node.js", "Express.js", "MongoDB"]),
        ("Tech stack: Go, React", ["Go", "React"]),
    ],
)
def test_ambiguous_names_with_evidence_are_skills(find, text, expected):
    assert find(text) == expected


def test_skills_section_accepts_listed_items_but_not_sentences(find):
    assert find("go, r, c, excel", "skills") == ["Go", "R", "C", "Microsoft Excel"]
    assert find("Languages: C, C++, C#, Go 1.21", "skills") == ["C", "C++", "C#", "Go"]
    assert find("Able to go the extra mile", "skills") == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("C#/.NET and C/C++", ["C#", ".NET", "C", "C++"]),
        ("Node.js.", ["Node.js"]),
        ("CI / CD with GitHub Actions", ["CI/CD", "GitHub Actions"]),
        ("ASP.NET Core", ["ASP.NET Core"]),
        ("Python3,Django;JS", ["Python", "Django", "JavaScript"]),
        ("k8s, postgres and sklearn", ["Kubernetes", "PostgreSQL", "scikit-learn"]),
        ("1.Python 2.Django", ["Python", "Django"]),
    ],
)
def test_aliases_and_special_characters(find, text, expected):
    assert find(text) == expected


def test_longest_name_wins(find):
    assert find("React Native and Spring Boot") == ["React Native", "Spring Boot"]
    assert find("Machine\nLearning") == ["Machine Learning"]


def test_match_reports_its_source(matcher):
    [match] = matcher.find({"projects": "First line\n• Deployed on k8s daily\nLast line"})
    assert (match.key, match.text, match.section) == ("Kubernetes", "k8s", "projects")
    assert match.context == "Deployed on k8s daily"


def test_long_context_is_trimmed_around_the_match(matcher):
    [match] = matcher.find({"summary": "word " * 200 + "Kubernetes" + " word" * 200})
    assert "Kubernetes" in match.context
    assert len(match.context) <= MAX_CONTEXT_CHARS


def test_huge_line_is_matched_quickly(matcher):
    started = time.monotonic()
    text = "Built Python, Go and Node.js services. " * 5000  # Near the parser's text limit.
    assert len(matcher.find({"experience": text})) == 15000
    assert time.monotonic() - started < 15


def test_ai_code_does_not_import_django():
    code = (
        "import sys, ai.embeddings.documents; from ai.skills.matcher import SkillMatcher; "
        "SkillMatcher([]); sys.exit(any(m.split('.')[0] == 'django' for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
