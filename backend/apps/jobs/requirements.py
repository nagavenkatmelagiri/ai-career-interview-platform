"""What a job asks for, as shown to the user and used for scoring."""
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from apps.jobs.models import JobDescription, JobSkill
from apps.skills.models import SkillCategory


@dataclass(frozen=True)
class Requirement:
    """One skill the job asks for, or several of which any one is enough."""
    rows: tuple[JobSkill, ...]
    is_required: bool
    source: str | None
    assumed: bool

    @property
    def name(self) -> str:
        return " or ".join(row.skill.name for row in self.rows)

    @property
    def importance(self) -> Decimal:
        return max(row.importance_weight for row in self.rows)

    @property
    def is_soft(self) -> bool:
        return all(row.skill.category == SkillCategory.SOFT_SKILL for row in self.rows)


def job_requirements(job: JobDescription, job_skills: Iterable[JobSkill] | None = None) -> list[Requirement]:
    """Combine the job's current skill rows with the choices found in its text.

    A removed row leaves its group. Jobs analyzed before choices were supported have no
    groups, so each of their skills counts separately. Pass `job_skills` when they are already loaded.
    """
    if job_skills is None:
        job_skills = JobSkill.objects.filter(
            job_description=job, is_deleted=False, skill__is_deleted=False).select_related("skill")
    rows = {str(row.skill_id): row for row in job_skills}
    details = {item["skill_id"]: item for item in job.parsed_requirements.get("skills", [])}
    found, grouped = [], set()
    for group in job.parsed_requirements.get("alternatives", []):
        options = tuple(rows[skill_id] for skill_id in group["skill_ids"] if skill_id in rows)
        if options:
            # Edits count once they agree. One skill can be in a required and a preferred choice.
            needs = {row.is_required for row in options}
            is_required = needs.pop() if len(needs) == 1 else group["is_required"]
            found.append(Requirement(options, is_required, group["source"], group["assumed"]))
            grouped.update(group["skill_ids"])
    for skill_id, row in rows.items():
        if skill_id not in grouped:
            item = details.get(skill_id, {})
            found.append(Requirement((row,), row.is_required, item.get("source"), item.get("assumed", False)))
    # Required first, then the most important, then by name so the order is stable.
    return sorted(found, key=lambda item: (not item.is_required, -item.importance, item.name.lower()))
