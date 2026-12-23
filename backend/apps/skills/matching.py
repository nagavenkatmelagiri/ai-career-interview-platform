from ai.skills.matcher import SkillMatcher, SkillTerms
from apps.skills.catalog import read_catalog
from apps.skills.models import Skill


def build_matcher() -> SkillMatcher:
    """Build a matcher for every skill in the database. Match keys are skill ids as text."""
    # The "ambiguous" marks exist only in the skill list, not in the database.
    ambiguous = {entry["name"]: frozenset(entry.get("ambiguous", [])) for entry in read_catalog()}
    skills = Skill.objects.filter(is_deleted=False).values_list("pk", "name", "aliases")
    return SkillMatcher(
        SkillTerms(str(pk), name, tuple(aliases), ambiguous.get(name, frozenset()))
        for pk, name, aliases in skills
    )
