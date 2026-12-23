"""Find skills in a parsed resume and embed it for search."""
import logging
import re

from ai.embeddings.documents import embed_document
from ai.skills.matcher import SKILLS_SECTION, SkillMatch, SkillMatcher, SkillTerms
from apps.resumes.models import ParsingStatus, Resume, ResumeSkill
from apps.skills.catalog import read_catalog
from apps.skills.models import Skill

logger = logging.getLogger(__name__)

_IGNORED_SECTIONS = {"contact", "interests", "references", "declaration"}
# Degree names such as "Electronics and Communication" look like skills.
_IGNORED_FOR_SKILLS = {"education"}
_CONTACT_LINE = re.compile(r"@|https?:|www\.|linkedin\.com|github\.com|(?:\d[\s().-]*){8}", re.IGNORECASE)


def analyze_resume(resume_id) -> None:
    """Save the skills and embedding of a parsed resume. Safe to run more than once.

    Existing ResumeSkill rows are never changed, so edits and removals (is_deleted) by a
    person are kept. Skills are saved first and survive an embedding failure.
    """
    resume = Resume.objects.get(pk=resume_id)
    if resume.status != ParsingStatus.COMPLETED or resume.is_deleted:
        logger.info("Skipped analysis of resume %s: not parsed or deleted", resume_id)
        return
    sections = _useful_sections(resume.parsed_json or {})

    matches = _build_matcher().find(
        {name: text for name, text in sections.items() if name not in _IGNORED_FOR_SKILLS}
    )
    ResumeSkill.objects.bulk_create(
        [
            ResumeSkill(resume=resume, skill_id=skill_id, source_context=match.context)
            for skill_id, match in _best_match_per_skill(matches).items()
        ],
        ignore_conflicts=True,
    )

    resume.embedding = embed_document("\n".join(sections.values()))
    resume.save(update_fields=["embedding", "updated_at"])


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


def _build_matcher() -> SkillMatcher:
    # The "ambiguous" marks exist only in the skill list, not in the database.
    ambiguous = {entry["name"]: frozenset(entry.get("ambiguous", [])) for entry in read_catalog()}
    skills = Skill.objects.filter(is_deleted=False).values_list("pk", "name", "aliases")
    return SkillMatcher(
        SkillTerms(str(pk), name, tuple(aliases), ambiguous.get(name, frozenset()))
        for pk, name, aliases in skills
    )


def _best_match_per_skill(matches: list[SkillMatch]) -> dict[str, SkillMatch]:
    """Prefer a mention that shows the skill in use over one in a plain skills list."""
    best: dict[str, SkillMatch] = {}
    for match in matches:
        current = best.setdefault(match.key, match)
        if current.section == SKILLS_SECTION and match.section != SKILLS_SECTION:
            best[match.key] = match
    return best
