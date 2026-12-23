import io
import json
import time
from datetime import date
from pathlib import Path

import docx
import pytest

from ai.parsing.clean import clean_text
from ai.parsing.dates import find_date_range, total_months
from ai.parsing.parser import parse_resume
from ai.parsing.sections import split_sections
from ai.parsing.structure import extract_structure

FIXTURES = Path(__file__).parent / "fixtures" / "resumes"
TODAY = date(2024, 6, 15)


def structure(text):
    return extract_structure(split_sections(clean_text(text)), [], TODAY)


def test_single_column_pdf():
    data = parse_resume((FIXTURES / "single_column.pdf").read_bytes(), TODAY).data

    assert data["contact"] == {
        "name": "Priya Sharma",
        "email": "priya.sharma@example.com",
        "phone": "+91 98765 43210",
        "linkedin": "https://www.linkedin.com/in/priya-sharma-example",
        "github": "github.com/priya-example",
        "other_links": [],
    }
    assert [(e["title"], e["organization"], e["start"], e["end"], e["months"]) for e in data["experience"]] == [
        ("Software Engineer", "Acme Technologies", "2022-01", None, 30),
        ("Software Engineer Intern", "Globex Solutions", "2021-06", "2021-12", 7),
    ]
    assert len(data["experience"][0]["description"]) == 2  # The wrapped line is rejoined.
    assert data["total_experience_months"] == 37
    assert data["education"][0]["degree"] == "B.Tech in Computer Science"
    assert data["education"][0]["grade"] == "8.7/10"
    assert data["projects"][0]["name"] == "Movie Recommendation System"
    assert len(data["projects"][0]["description"]) == 2
    assert "AWS (EC2, S3)" in data["skills"] and "CI/CD" in data["skills"]
    assert data["certifications"] == ["AWS Certified Cloud Practitioner"]
    assert data["warnings"] == []
    json.dumps(data)


def test_two_column_pdf():
    data = parse_resume((FIXTURES / "two_column.pdf").read_bytes(), TODAY).data

    assert data["contact"]["name"] == "Arjun Mehta"
    assert data["contact"]["phone"] == "(415) 555-0132"
    assert data["skills"] == ["Python", "Power BI", "SQL", "Tableau"]
    assert data["languages"] == ["English", "Hindi"]
    assert [(e["title"], e["organization"]) for e in data["experience"]] == [
        ("Data Analyst", "Initech"), ("Junior Data Analyst", "Umbrella Retail")]


@pytest.mark.parametrize("text, start, end", [
    ("Jan 2020 - Present", "2020-01", None),
    ("January, 2020 to March 2021", "2020-01", "2021-03"),
    ("06/2021 - 08/2022", "2021-06", "2022-08"),
    ("Jun - Aug 2022", "2022-06", "2022-08"),
    ("Sept. 2019 - till date", "2019-09", None),
    ("2017-2021", "2017", "2021"),
])
def test_date_ranges(text, start, end):
    found = find_date_range(text)
    assert (found.start, found.end) == (start, end)


@pytest.mark.parametrize("text", ["Graduated 2021", "98765 43210", "2021 - 2019", "Built 20 - 30 APIs", "marching to 2020"])
def test_text_that_is_not_a_date_range(text):
    assert find_date_range(text) is None


def test_overlapping_jobs_are_counted_once():
    ranges = [find_date_range(t) for t in ("Jan 2020 - Dec 2020", "Jul 2020 - Jun 2021", "Jan 2022 - Jan 2022")]
    assert total_months(ranges, TODAY) == 19


def test_heading_variants():
    sections = split_sections(clean_text(
        "Jo Doe\nS K I L L S\nPython\nWORK EXPERIENCE:\nBuilt the skills matrix\nTechnologies: Go\n"
        "Education & Training\nMIT\nTECHNICAL SKILLS: Rust"))
    assert sections["skills"] == ["Python", "Rust"]
    assert sections["experience"] == ["Built the skills matrix", "Technologies: Go"]
    assert sections["education"] == ["MIT"]


def test_indian_fresher_education():
    entries = structure(
        "EDUCATION\nB.Tech, Artificial Intelligence & Data Science | 2021 - 2025\nABC Institute of Technology\n"
        "CGPA: 8.4\nIntermediate (MPC), Narayana Junior College, 2021 - 94.5%\n"
        "10th Class, Zilla Parishad High School, 2019 - 9.8 GPA")["education"]
    assert [(e["degree"], e["institution"], e["end"], e["grade"]) for e in entries] == [
        ("B.Tech", "ABC Institute of Technology", "2025", "8.4"),
        ("Intermediate (MPC)", "Narayana Junior College", "2021", "94.5%"),
        ("10th Class", "Zilla Parishad High School", "2019", "9.8"),
    ]


def test_bulleted_experience_and_projects():
    result = structure(
        "EXPERIENCE\nData Engineer at Initech\nJan 2021 - Dec 2022\n• Built pipelines in Spark\nand Airflow\n"
        "• Led migration\nData Analyst at Hooli\nJan 2020 - Dec 2020\n• Wrote SQL\n"
        "PROJECTS\nChat App | React, Node.js\n• Built sockets\nPortfolio Site\n• Used Next.js")
    first, second = result["experience"]
    assert (first["title"], first["organization"]) == ("Data Engineer", "Initech")
    assert first["description"] == ["Built pipelines in Spark and Airflow", "Led migration"]
    assert (second["title"], second["organization"]) == ("Data Analyst", "Hooli")
    assert [p["name"] for p in result["projects"]] == ["Chat App | React, Node.js", "Portfolio Site"]
    assert result["projects"][0]["description"] == ["Built sockets"]


PROJECTS = """PROJECTS
PlantPal - Indoor Garden Tracker plantpal-web.example.app - Code
Svelte, Flask, SQLite, Docker
• Built a site that reminds 200 people to water their plants.
• Designed the watering planner with separate services for the reminders, the photographs and the
weather forecasts.
Distributed Kite Simulator In Development
Rust, Redis, Docker
• Developing a simulator that runs across several computers.
AI-Assisted Recipe Scaler In Progress
Python, NumPy
• Implemented unit conversion for metric and imperial quantities in more than forty different recipe
collections.
Automated Chess Clock
Go, gRPC
• Trained on nothing at all"""


def test_projects_with_technologies_status_and_links():
    projects = structure(PROJECTS)["projects"]
    assert [(p["name"], p["technologies"], p["status"], p["links"], p["link_labels"]) for p in projects] == [
        ("PlantPal - Indoor Garden Tracker", ["Svelte", "Flask", "SQLite", "Docker"], None,
         ["plantpal-web.example.app"], ["Code"]),
        ("Distributed Kite Simulator", ["Rust", "Redis", "Docker"], "In Development", [], []),
        ("AI-Assisted Recipe Scaler", ["Python", "NumPy"], "In Progress", [], []),
        ("Automated Chess Clock", ["Go", "gRPC"], None, [], []),
    ]
    assert [len(p["description"]) for p in projects] == [2, 1, 1, 1]
    assert projects[0]["description"][1].endswith("and the weather forecasts.")


@pytest.mark.parametrize(
    "title, name, status, links, labels",
    [
        ("Kite Shop | https://kites.example.com/shop | GitHub", "Kite Shop", None,
         ["https://kites.example.com/shop"], ["GitHub"]),
        ("Kite Shop (Live Demo) (Ongoing)", "Kite Shop", "Ongoing", [], ["Live Demo"]),
        ("Kite Shop kites.com", "Kite Shop", None, ["kites.com"], []),
        # Parts of a real name stay in it.
        ("QR Code", "QR Code", None, [], []),
        ("Chat with socket.io", "Chat with socket.io", None, [], []),
        ("Portfolio in Next.js", "Portfolio in Next.js", None, [], []),
        ("Tic-Tac-Toe", "Tic-Tac-Toe", None, [], []),
        ("In Development", "In Development", None, [], []),
    ],
)
def test_project_titles(title, name, status, links, labels):
    [project] = structure(f"PROJECTS\n{title}\n• Did things")["projects"]
    assert (project["name"], project["status"], project["links"], project["link_labels"]) == (
        name, status, links, labels)


def test_wrapped_descriptions_are_not_projects():
    [project] = structure(
        "PROJECTS\nKite Shop\n"
        "• Improved the checkout for customers in many different countries, which was first\n"
        "Tested with\nPython, Docker\n• Wrote tests")["projects"][:1]
    assert project["name"] == "Kite Shop"
    assert "Tested with" in " ".join(project["description"])


def test_labelled_technologies():
    [first, second] = structure(
        "PROJECTS\nKite Shop\nTech Stack: Go, Redis,\nDocker\n• Sold kites\n"
        "Kite Blog\n• Wrote posts\n• Tools: Hugo")["projects"]
    assert (first["technologies"], first["description"]) == (["Go", "Redis", "Docker"], ["Sold kites"])
    assert (second["technologies"], second["description"]) == (["Hugo"], ["Wrote posts"])


def test_a_subtitle_is_not_a_technology_list():
    [project] = [p for p in structure(
        "PROJECTS\nKite Shop\nTeam Lead, Pune\n• Sold kites")["projects"] if p["technologies"]] or [None]
    assert project is None


def test_coursework_and_coding_practice_have_their_own_sections():
    result = structure(
        "CERTIFICATIONS\n• Kite Safety Level 1\nCODING PRACTICE\nExampleJudge\n• Solve puzzles weekly\n"
        "EDUCATION\nB.Tech in Kite Design 2020 - 2024\nExample University\nRelevant Coursework\n"
        "Aerodynamics, Knots, Weather, Fabric Science, Colour Theory, History of Flight, Wind\n"
        "Tunnels, Statistics\nIntermediate, Example Junior College, 2020 - 91%")
    assert result["certifications"] == ["Kite Safety Level 1"]
    assert result["coding_practice"] == ["ExampleJudge", "Solve puzzles weekly"]
    assert result["coursework"][-2:] == ["Wind Tunnels", "Statistics"]
    # A school listed after the coursework still belongs to education.
    assert [(e["degree"], e["end"]) for e in result["education"]] == [
        ("B.Tech in Kite Design", "2024"), ("Intermediate", "2020")]
    assert structure("SKILLS\nPython\nCompetitive Programming\nGit")["skills"] == [
        "Python", "Competitive Programming", "Git"]


@pytest.mark.parametrize("text, warning", [
    ("Asha Rao\nSkills\nPython", "experience_section_not_found"),
    ("Asha Rao\nExperience\nKite tester", "experience_dates_not_found"),
    ("Asha Rao\nJust some text", "no_sections_found"),
])
def test_missing_experience_is_told_apart_from_unreadable(text, warning):
    document = docx.Document()
    for line in text.split("\n") + ["Some more words so that the document is long enough to be read."]:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    assert parse_resume(buffer.getvalue(), TODAY).data["warnings"] == [warning]


def test_missing_information_is_empty_not_invented():
    result = structure("Some text without any structure\nand no contact details")
    assert result["contact"]["name"] is None and result["contact"]["email"] is None
    assert result["experience"] == [] and result["skills"] == []


def test_docx_with_tab_aligned_columns():
    document = docx.Document()
    for text in ("Jane Doe", "jane@example.com\t+1 415 555 0132", "Experience",
                 "Acme Corp\tPune", "Software Engineer\tJan 2020 – Dec 2021"):
        document.add_paragraph(text)
    document.add_paragraph("Built APIs", style="List Bullet")
    buffer = io.BytesIO()
    document.save(buffer)

    data = parse_resume(buffer.getvalue(), TODAY).data

    assert data["contact"]["phone"] == "+1 415 555 0132"
    job = data["experience"][0]
    assert (job["title"], job["organization"], job["months"]) == ("Software Engineer", "Acme Corp", 24)
    assert job["description"] == ["Built APIs"]


def test_skill_separators():
    assert structure("SKILLS\nCloud: AWS (EC2, S3), Azure | GCP; aws (ec2, s3)\nC++, Broken (list, Go")["skills"] == [
        "AWS (EC2, S3)", "Azure", "GCP", "C++", "Broken (list", "Go"]


@pytest.mark.parametrize("text", ["•", "(,", "a", "a.", "1 ", "a@", "jan ", "Jan 2020 - Mar 2020\n",
                                  "App - Code\n", "a.b", "Go, ", "Automated App\nGo, C\n"])
@pytest.mark.parametrize("heading", ["", "SKILLS\n", "EXPERIENCE\n", "EDUCATION\n", "PROJECTS\n"])
def test_hostile_text_is_parsed_quickly(heading, text):
    started = time.perf_counter()
    structure(heading + text * (200_000 // len(text)))
    assert time.perf_counter() - started < 5
