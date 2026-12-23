"""Load the curated skill list in data/skills.json into the Skill table."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction

from apps.skills.models import Skill, SkillCategory

CATALOG_PATH = Path(__file__).parent / "data" / "skills.json"

_REQUIRED_KEYS = {"name", "category", "aliases"}
# "ambiguous" lists terms that are also ordinary words or single letters ("Go", "R").
# "interchangeable" names a family of rivals: "React/Angular" in a job means either one.
# Both guide text matching and are not stored in the database.
_OPTIONAL_KEYS = {"ambiguous", "interchangeable"}
_MAX_LENGTH = Skill._meta.get_field("name").max_length


class CatalogError(Exception):
    """The skill list is invalid or conflicts with the database."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass
class LoadResult:
    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: int = 0


def read_catalog(path: Path = CATALOG_PATH) -> list[dict]:
    """Read and validate the list. Raises CatalogError naming every problem found."""
    try:
        entries = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CatalogError([f"Could not read {path}: {exc}"]) from exc
    if not isinstance(entries, list) or not entries:
        raise CatalogError(["The file must contain a non-empty list of skills."])

    problems: list[str] = []
    owners: dict[str, str] = {}  # Case-insensitive name or alias -> skill name
    for position, entry in enumerate(entries, start=1):
        shape_problem = _check_shape(entry)
        if shape_problem:
            problems.append(f"Entry {position}: {shape_problem}")
            continue
        name = entry["name"]
        for term in [name, *entry["aliases"]]:
            owner = owners.setdefault(term.casefold(), name)
            if owner is not name:
                problems.append(f'Entry {position}: "{term}" ({name}) is already used by {owner}.')
        own_terms = {name, *entry["aliases"]}
        for term in entry.get("ambiguous", []):
            if term not in own_terms:
                problems.append(f'Entry {position}: ambiguous term "{term}" is not a name or alias of {name}.')
        if len({t.casefold() for t in own_terms}) != 1 + len(entry["aliases"]):
            problems.append(f"Entry {position}: {name} repeats its name or an alias.")
    if problems:
        raise CatalogError(problems)
    return entries


def _check_shape(entry) -> str | None:
    if not isinstance(entry, dict):
        return "must be an object."
    keys = set(entry)
    if not _REQUIRED_KEYS <= keys <= _REQUIRED_KEYS | _OPTIONAL_KEYS:
        return f"has missing or unknown keys: {sorted(keys)}."
    if not isinstance(entry["aliases"], list) or not isinstance(entry.get("ambiguous", []), list):
        return "aliases and ambiguous must be lists."
    for term in [entry["name"], *entry["aliases"], *entry.get("ambiguous", [])]:
        if not isinstance(term, str) or not term or term != term.strip() or len(term) > _MAX_LENGTH:
            return f"{term!r} must be trimmed text of 1 to {_MAX_LENGTH} characters."
    if not isinstance(entry.get("interchangeable", ""), str):
        return "interchangeable must be text."
    if entry["category"] not in SkillCategory.values:
        return f"unknown category {entry['category']!r}."
    return None


@transaction.atomic
def load_catalog(entries: list[dict], *, dry_run: bool = False) -> LoadResult:
    """Create missing skills and update changed ones, matching on Skill.name.

    Skills that are not in the list are never changed or deleted.
    """
    existing = {skill.name: skill for skill in Skill.objects.defer("embedding")}
    _check_database_conflicts(entries, existing)

    result = LoadResult()
    for entry in entries:
        name = entry["name"]
        values = {"canonical_name": name, "category": entry["category"], "aliases": entry["aliases"]}
        skill = existing.get(name)
        if skill is None:
            result.created.append(name)
            if not dry_run:
                Skill.objects.create(name=name, **values)
            continue
        changed = [key for key, value in values.items() if getattr(skill, key) != value]
        if not changed:
            result.unchanged += 1
            continue
        result.updated.append(name)
        if not dry_run:
            for key in changed:
                setattr(skill, key, values[key])
            if "aliases" in changed:
                skill.embedding = None  # Built from the old aliases.
                changed.append("embedding")
            skill.save(update_fields=[*changed, "updated_at"])
    return result


def _check_database_conflicts(entries: list[dict], existing: dict[str, Skill]) -> None:
    """Refuse to make a term point to two skills, such as "Javascript" and "JavaScript"."""
    owners = {term.casefold(): e["name"] for e in entries for term in [e["name"], *e["aliases"]]}
    listed = {entry["name"] for entry in entries}
    problems = [
        f'Existing skill "{skill.name}" uses "{term}", which the list gives to {owners[term.casefold()]}.'
        for skill in existing.values()
        if skill.name not in listed
        for term in [skill.name, *skill.aliases]
        if term.casefold() in owners
    ]
    if problems:
        raise CatalogError(problems)
