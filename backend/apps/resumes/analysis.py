"""Find skills in a parsed resume and embed it for search."""
import logging
import re

from django.db import transaction
from django.utils import timezone

from ai.embeddings.documents import embed_document
from ai.skills.matcher import SKILLS_SECTION, SkillMatch
from apps.resumes.models import ParsingStatus, Resume, ResumeSkill
from apps.skills.matching import build_matcher

logger = logging.getLogger(__name__)

_IGNORED_SECTIONS = {"contact", "interests", "references", "declaration"}
# Degree names such as "Electronics and Communication" look like skills.
# Having taken a course is weak evidence of a skill.
_IGNORED_FOR_SKILLS = {"education", "coursework"}
_CONTACT_LINE = re.compile(r"@|https?:|www\.|linkedin\.com|github\.com|(?:\d[\s().-]*){8}", re.IGNORECASE)


def analyze_resume(resume_id) -> None:
    """Save the skills and embedding of a parsed resume. Safe to run more than once.

    Existing ResumeSkill rows are never changed, so edits and removals (is_deleted) by a
    person are kept. Skills are saved first and survive an embedding failure.
    """
    resume = Resume.objects.filter(pk=resume_id).first()
    if resume is None or resume.status != ParsingStatus.COMPLETED or resume.is_deleted:
        logger.info("Skipped analysis of resume %s: not parsed or deleted", resume_id)
        return
    sections = _useful_sections(resume.parsed_json or {})

    matches = build_matcher().find(
        {name: text for name, text in sections.items() if name not in _IGNORED_FOR_SKILLS}
    )
    with transaction.atomic():
        if not Resume.objects.select_for_update().filter(pk=resume_id).exists():
            return  # Deleted while its skills were being found.
        ResumeSkill.objects.bulk_create(
            [
                ResumeSkill(resume=resume, skill_id=skill_id, source_context=match.context)
                for skill_id, match in _best_match_per_skill(matches).items()
            ],
            ignore_conflicts=True,
        )

    embedding = embed_document("\n".join(sections.values()))
    Resume.objects.filter(pk=resume_id).update(embedding=embedding, updated_at=timezone.now())


def _useful_sections(parsed: dict) -> dict[str, str]:
    sections = {
        name: text for name, text in parsed.get("sections", {}).items() if name not in _IGNORED_SECTIONS
    }
    if "header" in sections:
        # Keep a headline or summary, but not the person's name and contact details.
        name = (parsed.get("contact") or {}).get("name")
        lines = sections["header"].split("\n")
        sections["header"] = "\n".join(
            line for line in lines if line != name and not _CONTACT_LINE.search(line)
        )
    return sections


def _best_match_per_skill(matches: list[SkillMatch]) -> dict[str, SkillMatch]:
    """Prefer a mention that shows the skill in use over one in a plain skills list."""
    best: dict[str, SkillMatch] = {}
    for match in matches:
        current = best.setdefault(match.key, match)
        if current.section == SKILLS_SECTION and match.section != SKILLS_SECTION:
            best[match.key] = match
    return best
