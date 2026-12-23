"""Split cleaned resume text into named sections."""
import re

from ai.parsing.clean import BULLET

HEADER = "header"

_ALIASES = {
    "contact": "contact, contact details, contact information, contact info, personal details, personal information",
    "summary": "summary, professional summary, career summary, executive summary, profile, professional profile, "
               "career profile, profile summary, about, about me, objective, career objective, professional objective",
    "experience": "experience, work experience, professional experience, relevant experience, employment, "
                  "employment history, work history, career history, internship, internships, "
                  "internship experience, industry experience, experience and internships",
    "education": "education, academic background, academics, academic details, academic qualifications, "
                 "educational qualifications, educational background, qualifications, education and training",
    "skills": "skills, technical skills, key skills, core skills, skill set, skills summary, core competencies, "
              "technical proficiency, technical expertise, technologies, areas of expertise, soft skills, "
              "skills and tools, skills and technologies, tools and technologies, technical skills and tools",
    "projects": "projects, personal projects, academic projects, key projects, selected projects, "
                "project experience, projects undertaken, major projects",
    "certifications": "certifications, certificates, licenses and certifications, certifications and courses, "
                      "courses, courses and certifications, training, certifications and training",
    "coursework": "coursework, relevant coursework, key coursework, academic coursework, selected coursework, "
                  "relevant courses",
    "coding_practice": "coding practice, coding profiles, coding platforms, competitive programming, "
                       "competitive coding, coding practice and profiles, problem solving practice",
    "achievements": "achievements, awards, honors, honours, accomplishments, awards and achievements, "
                    "achievements and awards, honors and awards, awards and honors, key achievements",
    "publications": "publications, research, research publications, papers",
    "languages": "languages, languages known, language proficiency",
    "activities": "activities, extracurricular activities, extra curricular activities, co curricular activities, "
                  "volunteering, volunteer experience, volunteer work, leadership, leadership experience, "
                  "positions of responsibility",
    "interests": "interests, hobbies, hobbies and interests",
    "references": "references",
    "declaration": "declaration",
}


def _key(text: str) -> str:
    # Ignoring spaces also matches letter-spaced headings such as "S K I L L S".
    return re.sub(r"[^a-z]", "", text.lower().replace("&", "and"))


# Coursework is often a block inside education, with an earlier school after it.
_EDUCATION_LINE = re.compile(
    r"\b(?:19|20)\d{2}\b|\b(?:university|college|institute|school|bachelor|master|diploma|intermediate|b\.?\s?tech)\b",
    re.IGNORECASE)

_SECTION_BY_KEY = {_key(a): name for name, aliases in _ALIASES.items() for a in aliases.split(",")}


def match_heading(line: str, current: str) -> tuple[str, str] | None:
    """Return (section, text after the heading) if the line is a heading."""
    if line.startswith(BULLET) or len(line) > 200:
        return None
    if len(line) <= 60 and not line.endswith((".", ",")):
        section = _SECTION_BY_KEY.get(_key(line))
        if section == "coding_practice" and current == "skills" and not line.isupper():
            return None  # "Competitive Programming" can be an item in a skills list.
        if section and not re.search(r"\d", line):
            return section, ""

    # "Skills: Python, Django". Only for sections commonly written on one line:
    # "Languages: Python" is normally a row inside the skills section.
    label, separator, rest = line.partition(":")
    if separator and rest.strip() and _SECTION_BY_KEY.get(_key(label)) in ("skills", "summary"):
        # Job and project entries often contain their own "Technologies: ..." line.
        if current not in ("experience", "projects", "skills") or label.isupper():
            return _SECTION_BY_KEY[_key(label)], rest.strip()
    return None


def split_sections(text: str) -> dict[str, list[str]]:
    """Map section names to their lines. Text before the first heading is the header."""
    sections: dict[str, list[str]] = {HEADER: []}
    current = previous = HEADER
    for line in text.split("\n"):
        heading = match_heading(line, current) if line else None
        if heading:
            previous, (current, rest) = current, heading
            sections.setdefault(current, [])
            if rest:
                sections[current].append(rest)
        elif line:
            if current == "coursework" and previous == "education" and _EDUCATION_LINE.search(line):
                current = "education"
            sections[current].append(line)
    return sections
