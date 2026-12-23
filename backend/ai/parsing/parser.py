"""Resume parsing entry point. Framework-independent."""
from dataclasses import dataclass
from datetime import date

from ai.parsing.clean import clean_text
from ai.parsing.extract import extract
from ai.parsing.sections import HEADER, split_sections
from ai.parsing.structure import extract_structure

SCHEMA_VERSION = 2  # 2 added project details, coursework and coding_practice


@dataclass
class ParsedResume:
    text: str
    data: dict  # JSON-serializable


def parse_resume(data: bytes, today: date | None = None) -> ParsedResume:
    """Parse PDF or DOCX bytes. Raises ResumeParseError if the file is unusable."""
    extracted = extract(data)
    text = clean_text(extracted.text)
    sections = split_sections(text)
    structure = extract_structure(sections, extracted.links, today or date.today())

    warnings = []
    if set(sections) == {HEADER}:
        warnings.append("no_sections_found")
    if sections.get("experience") and not structure["experience"]:
        warnings.append("experience_dates_not_found")
    elif "experience" not in sections and set(sections) != {HEADER}:
        warnings.append("experience_section_not_found")
    if not structure["contact"]["name"]:
        warnings.append("name_not_found")

    return ParsedResume(text, {
        "schema_version": SCHEMA_VERSION,
        **structure,
        "sections": {name: "\n".join(lines) for name, lines in sections.items() if lines},
        "warnings": warnings,
    })
