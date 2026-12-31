"""Compare a resume with a job. Takes milliseconds, so it runs without Celery."""
from collections.abc import Collection
from decimal import Decimal

from django.db import transaction

from ai.matching.scoring import JobSkillInput, Score, score_match
from apps.jobs.models import JobDescription, JobVisibility
from apps.jobs.requirements import Requirement, job_requirements
from apps.jobs.services import JobStatus, job_status, readable_jobs
from apps.matching.models import MatchAnalysis
from apps.resumes.models import ParsingStatus, Resume, ResumeSkill
from apps.resumes.services import resume_error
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
    """Compare the user's own resume with a job they may use, save the result and return a full report.

    Each resume and job pair has one MatchAnalysis, which is updated on every run.
    """
    with transaction.atomic():
        resume, job = lock_ready_pair(user, resume_id, job_id)
        return _to_report(_save(user, resume, job, compare(resume, job)))


def lock_ready_pair(user, resume_id, job_id) -> tuple[Resume, JobDescription]:
    """Return the user's own resume and a job they may use once both are analyzed, or raise MatchError.

    Call it in a transaction. Locking both makes simultaneous requests and deletions wait.
    """
    if user is None or user.pk is None:  # filter(user=None) would find jobs that have no owner.
        raise MatchError("not_found", "The resume or job was not found.")
    resume = Resume.objects.select_for_update().filter(pk=resume_id, user=user, is_deleted=False).first()
    job = readable_jobs(user).select_for_update().filter(pk=job_id).first()
    if resume is None or job is None:
        raise MatchError("not_found", "The resume or job was not found.")
    if job.visibility == JobVisibility.CLOSED:
        raise MatchError("job_closed", "This job is closed, so nothing new can be started with it.")
    check_resume_ready(resume)
    if job_status(job) is JobStatus.FAILED:
        raise MatchError("job_failed", "The job description could not be analyzed, so it cannot be used.")
    if job_status(job) is JobStatus.PENDING:
        raise MatchError("job_processing", "The job is still being analyzed. Please try again shortly.")
    return resume, job


def check_resume_ready(resume: Resume) -> None:
    """Raise MatchError unless the resume is analyzed."""
    if resume.status == ParsingStatus.FAILED or resume_error(resume, resume.embedding is not None):
        raise MatchError("resume_failed", "The resume could not be processed. Open it to see why.")
    if resume.status != ParsingStatus.COMPLETED or resume.embedding is None:
        raise MatchError("resume_processing", "The resume is still being analyzed. Please try again shortly.")


def get_match(user, resume_id, job_id) -> dict:
    """Return the report saved by the last match_resume_to_job() run, without recalculating it."""
    analysis = None
    if user is not None and user.pk is not None:
        analysis = MatchAnalysis.objects.filter(
            user=user, resume_id=resume_id, job_description_id=job_id, is_deleted=False,
            resume__is_deleted=False, job_description__is_deleted=False,
        ).order_by("created_at").first()
    # Rows saved before reports were stored have no details, so they must be matched again.
    if analysis is None or "score_details" not in analysis.learning_roadmap:
        raise MatchError("match_not_found", "This resume and job have not been compared yet.")
    return _to_report(analysis)


def list_matches(user):
    """The user's saved comparisons, newest first. Leaves out deleted resumes and jobs."""
    return (
        MatchAnalysis.objects.filter(
            user=user, is_deleted=False, resume__is_deleted=False, job_description__is_deleted=False,
            learning_roadmap__has_key="score_details")
        .select_related("resume", "job_description")
        .only(
            "overall_score", "adjacent_skills", "missing_skills", "learning_roadmap", "updated_at",
            "resume__file_name", "job_description__title", "job_description__company")
        .order_by("-updated_at", "pk")
    )


def _to_report(analysis: MatchAnalysis) -> dict:
    return {
        "analysis_id": str(analysis.pk),
        "resume_id": str(analysis.resume_id),
        "job_id": str(analysis.job_description_id),
        "compared_at": analysis.updated_at,
        **analysis.learning_roadmap["score_details"],
        "matched_skills": analysis.matched_skills,
        "related_skills": analysis.adjacent_skills,
        "missing_skills": analysis.missing_skills,
        "priorities": analysis.learning_roadmap["priorities"],
    }


def compare(resume: Resume, job: JobDescription) -> dict:
    """Work out the report without saving it."""
    wanted = job_requirements(job)
    held = {
        row.skill_id: row
        for row in ResumeSkill.objects.filter(resume=resume, is_deleted=False, skill__is_deleted=False)
        .select_related("skill")
    }
    months, listed = _experience(resume)
    score = score_requirements(resume, job, wanted, held)

    matched, related, missing = [], [], []
    for item in wanted:
        years = max(row.minimum_years for row in item.rows)
        entry = {
            "skill": item.name,
            "options": [row.skill.name for row in item.rows],
            "category": item.rows[0].skill.category,
            "is_required": item.is_required,
            "assumed_required": item.is_required and item.assumed,
            "job_source": item.source,
            "years": f"{years.normalize():f} years asked for; not checked" if years else None,
        }
        met_by = [held[row.skill_id] for row in item.rows if row.skill_id in held]
        if met_by:
            matched.append({
                **entry,
                "met_by": [row.skill.name for row in met_by],
                "resume_source": met_by[0].source_context,
            })
        elif close := _related_skills([row.skill for row in item.rows], [row.skill for row in held.values()]):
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
        "notes": _notes(score, months, listed, job, any(row.minimum_years for item in wanted for row in item.rows)),
    }


def score_requirements(
    resume: Resume, job: JobDescription, wanted: list[Requirement], held_ids: Collection
) -> Score:
    """The one place that turns a resume and a job into a score, so a suggestion and its report always agree."""
    months, listed = _experience(resume)
    return score_match(
        [
            JobSkillInput(
                tuple(str(row.skill_id) for row in item.rows), item.is_soft, item.is_required, item.importance)
            for item in wanted
        ],
        {str(skill_id) for skill_id in held_ids},
        job.min_years_experience,
        months,
        listed,
    )


def _experience(resume: Resume) -> tuple[int | None, bool]:
    """The total months of work, or None if unknown, and whether the resume lists experience at all."""
    # Zero months means no dated work was found, which does not prove a lack of experience.
    parsed = resume.parsed_json or {}
    months = parsed.get("total_experience_months") or None
    # With no headings at all, the parser cannot tell whether experience is listed.
    sections = set(parsed.get("sections", {}))
    return months, "experience" in sections or sections <= {"header"}


def _related_skills(targets: list[Skill], held: list[Skill]) -> list[dict]:
    """Skills the person has that are close in meaning to one they lack."""
    best: dict[str, float] = {}
    for target in targets:
        # A one-letter name such as "C" or "R" gives the model almost nothing to compare.
        if target.category == SkillCategory.SOFT_SKILL or len(target.name) == 1 or target.embedding is None:
            continue
        for skill in held:
            if skill.category == target.category and len(skill.name) > 1 and skill.embedding is not None:
                value = _similarity(target.embedding, skill.embedding)
                if value >= RELATED_MIN_SIMILARITY:
                    best[skill.name] = max(value, best.get(skill.name, value))
    closest = sorted(best.items(), key=lambda item: (-item[1], item[0]))[:MAX_RELATED]
    return [{"skill": name, "similarity": value} for name, value in closest]


def _similarity(first, second) -> float | None:
    if first is None or second is None:
        return None
    # Stored vectors have length 1, so this is their cosine similarity.
    return round(sum(float(a) * float(b) for a, b in zip(first, second, strict=True)), 3)


def _notes(
    score: Score, months: int | None, listed: bool, job: JobDescription, has_skill_years: bool
) -> list[str]:
    notes = []
    if score.overall is None:
        notes.append("No score: no technical skills were recognised in the job, so a number would mislead.")
    if months is None and not listed:
        if job.min_years_experience and score.overall is not None:
            notes.append("No work experience section was found in the resume, so experience counts as zero.")
    elif months is None:
        notes.append(
            "The resume's total experience could not be read. This is not treated as zero experience."
            + (" The score covers the other parts only." if job.min_years_experience and score.overall is not None
               else ""))
    if has_skill_years:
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
            ],
            # There is no column for these. Keeping them makes the saved report complete.
            "score_details": {
                key: report[key] for key in ("overall_score", "parts", "text_similarity", "notes")
            },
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
