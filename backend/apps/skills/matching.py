from ai.skills.matcher import SkillMatcher, SkillTerms
from apps.skills.catalog import read_catalog
from apps.skills.models import Skill


def build_matcher() -> SkillMatcher:
    """Build a matcher for every skill in the database. Match keys are skill ids as text."""
    # These hints exist only in the skill list, not in the database.
    hints = {entry["name"]: entry for entry in read_catalog()}
    skills = Skill.objects.filter(is_deleted=False).values_list("pk", "name", "aliases", "category")
    return SkillMatcher(
        SkillTerms(
            str(pk), name, tuple(aliases), frozenset(hints.get(name, {}).get("ambiguous", [])),
            category, hints.get(name, {}).get("interchangeable", ""))
        for pk, name, aliases, category in skills
    )
