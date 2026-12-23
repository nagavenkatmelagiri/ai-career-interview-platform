"""Compare a resume with a job. Takes milliseconds, so it runs without Celery."""
from decimal import Decimal

from django.db import transaction

from ai.matching.scoring import JobSkillInput, Score, score_match
from apps.jobs.models import JobDescription, JobSkill
from apps.jobs.services import JobStatus, job_status
from apps.matching.models import MatchAnalysis
from apps.resumes.models import ParsingStatus, Resume, ResumeSkill
from apps.skills.models import Skill, SkillCategory

# The score columns cannot be empty. An impossible score cannot be mistaken for a real zero.
NOT_ASSESSED = Decimal(-1)

# Chosen by comparing the stored skill vectors: this keeps pairs such as Django and Flask
# and rejects Java and JavaScript (0.26). Only skills in the same category are compared.
RELATED_MIN_SIMILARITY = 0.445
MAX_RELATED = 3


class MatchError(Exception):
    """A match that cannot be made. `message` is safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def match_resume_to_job(user, resume_id, job_id) -> dict:
    """Compare the user's own resume and job, save the result and return a full report.

    Each resume and job pair has one MatchAnalysis, which is updated on every run.
    """
    if user is None or user.pk is None:  # filter(user=None) would find jobs that have no owner.
        raise MatchError("not_found", "The resume or job was not found.")
    with transaction.atomic():
        # Locking the resume stops two simultaneous runs from both creating a row.
        resume = (
            Resume.objects.select_for_update().filter(pk=resume_id, user=user, is_deleted=False).first())
        job = JobDescription.objects.filter(pk=job_id, user=user, is_deleted=False).first()
        if resume is None or job is None:
            raise MatchError("not_found", "The resume or job was not found.")
        if resume.status != ParsingStatus.COMPLETED or resume.embedding is None:
            raise MatchError("resume_not_ready", "The resume has not been analyzed yet.")
        if job_status(job) is not JobStatus.COMPLETED:
            raise MatchError("job_not_ready", "The job description has not been analyzed yet.")
        report = _compare(resume, job)
        report["analysis_id"] = str(_save(user, resume, job, report).pk)
    return report


def _compare(resume: Resume, job: JobDescription) -> dict:
    wanted = list(
        JobSkill.objects.filter(job_description=job, is_deleted=False, skill__is_deleted=False)
        .select_related("skill"))
    held = {
        row.skill_id: row
        for row in ResumeSkill.objects.filter(resume=resume, is_deleted=False, skill__is_deleted=False)
        .select_related("skill")
    }
    # Required first, then the most important, then by name so the order is stable.
    wanted.sort(key=lambda row: (not row.is_required, -row.importance_weight, row.skill.name.lower()))

    # Zero months means no dated work was found, which does not prove a lack of experience.
    months = (resume.parsed_json or {}).get("total_experience_months") or None
    score = score_match(
        [
            JobSkillInput(
                str(row.skill_id), row.skill.category == SkillCategory.SOFT_SKILL, row.is_required,
                row.importance_weight)
            for row in wanted
        ],
        {str(skill_id) for skill_id in held},
        job.min_years_experience,
        months,
    )

    job_sources = {item["skill_id"]: item for item in job.parsed_requirements.get("skills", [])}
    matched, related, missing = [], [], []
    for row in wanted:
        source = job_sources.get(str(row.skill_id), {})
        entry = {
            "skill": row.skill.name,
            "category": row.skill.category,
            "is_required": row.is_required,
            "assumed_required": row.is_required and source.get("assumed", False),
            "job_source": source.get("source"),
        }
        if row.minimum_years:
            entry["years"] = f"{row.minimum_years.normalize():f} years asked for; not checked"
        if row.skill_id in held:
            matched.append({**entry, "resume_source": held[row.skill_id].source_context})
        elif close := _related_skills(row.skill, [item.skill for item in held.values()]):
            related.append({**entry, "related_skills_held": close})
        else:
            missing.append(entry)

    return {
        "overall_score": _text(score.overall),
        "parts": {
            name: {"points": _text(part.points), "maximum": _text(part.maximum), "explanation": part.explanation}
            for name, part in score.parts.items()
        },
        "matched_skills": matched,
        "related_skills": related,  # Still gaps: they earn no points.
        "missing_skills": missing,
        "text_similarity": {
            "value": _similarity(resume.embedding, job.embedding),
            "note": "Overall similarity of the two texts, from 0 to 1. It does not affect the score.",
        },
        "notes": _notes(score, months, job, wanted),
    }


def _related_skills(target: Skill, held: list[Skill]) -> list[dict]:
    """Skills the person has that are close in meaning to one they lack."""
    # A one-letter name such as "C" or "R" gives the model almost nothing to compare.
    if target.category == SkillCategory.SOFT_SKILL or len(target.name) == 1 or target.embedding is None:
        return []
    close = [
        (_similarity(target.embedding, skill.embedding), skill.name)
        for skill in held
        if skill.category == target.category and len(skill.name) > 1 and skill.embedding is not None
    ]
    close = sorted((item for item in close if item[0] >= RELATED_MIN_SIMILARITY), reverse=True)
    return [{"skill": name, "similarity": value} for value, name in close[:MAX_RELATED]]


def _similarity(first, second) -> float | None:
    if first is None or second is None:
        return None
    # Stored vectors have length 1, so this is their cosine similarity.
    return round(sum(float(a) * float(b) for a, b in zip(first, second, strict=True)), 3)


def _notes(score: Score, months: int | None, job: JobDescription, wanted: list[JobSkill]) -> list[str]:
    notes = []
    if score.overall is None:
        notes.append("No score: no technical skills were recognised in the job, so a number would mislead.")
    if months is None:
        notes.append(
            "The resume's total experience could not be read. This is not treated as zero experience."
            + (" The score covers the other parts only." if job.min_years_experience and score.overall is not None
               else ""))
    if any(row.minimum_years for row in wanted):
        notes.append("Years for single skills are not checked, because only total experience is known.")
    return notes


def _text(value: Decimal | None) -> str:
    return "not assessed" if value is None else str(value)


def _save(user, resume: Resume, job: JobDescription, report: dict) -> MatchAnalysis:
    def column(value: str) -> Decimal:
        return NOT_ASSESSED if value == "not assessed" else Decimal(value)

    parts = report["parts"]
    gaps = sorted(report["related_skills"] + report["missing_skills"], key=lambda gap: not gap["is_required"])
    values = {
        "overall_score": column(report["overall_score"]),
        "hard_skill_score": column(parts["technical"]["points"]),
        "soft_skill_score": column(parts["soft"]["points"]),
        "experience_score": column(parts["experience"]["points"]),
        "matched_skills": report["matched_skills"],
        "adjacent_skills": report["related_skills"],
        "missing_skills": report["missing_skills"],
        "learning_roadmap": {
            "priorities": [
                {
                    "skill": gap["skill"],
                    "is_required": gap["is_required"],
                    "related_skills_held": [item["skill"] for item in gap.get("related_skills_held", [])],
                }
                for gap in gaps
            ]
        },
    }
    analysis = (
        MatchAnalysis.objects.filter(user=user, resume=resume, job_description=job, is_deleted=False)
        .order_by("created_at").first()
        or MatchAnalysis(user=user, resume=resume, job_description=job))
    for name, value in values.items():
        setattr(analysis, name, value)
    analysis.save()
    return analysis
