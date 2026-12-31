"""Rank the open jobs for one resume. Nothing is saved, so new and changed jobs count at once."""
from collections import defaultdict

from apps.jobs.models import JobSkill, JobVisibility
from apps.jobs.requirements import job_requirements
from apps.jobs.services import listed_jobs
from apps.matching.services import MatchError, check_resume_ready, score_requirements
from apps.resumes.models import Resume, ResumeSkill

MAX_SUGGESTIONS = 10


def suggest_jobs(user, resume_id) -> dict:
    """The open jobs that share a technical skill with the user's own resume, best match first.

    The scores are the ones a full comparison gives. The number of queries does not grow with the jobs.
    """
    resume = Resume.objects.filter(pk=resume_id, user=user, is_deleted=False).first()
    if resume is None:
        raise MatchError("not_found", "The resume was not found.")
    check_resume_ready(resume)

    held = dict(
        ResumeSkill.objects.filter(resume=resume, is_deleted=False, skill__is_deleted=False)
        .values_list("skill_id", "skill__name"))
    jobs = list(
        listed_jobs(user).filter(visibility=JobVisibility.OPEN).defer("raw_text", "embedding"))
    job_skills = defaultdict(list)
    for row in JobSkill.objects.filter(
            job_description__in=[job.pk for job in jobs], is_deleted=False, skill__is_deleted=False,
    ).select_related("skill").defer("skill__embedding"):
        job_skills[row.job_description_id].append(row)

    suggestions = []
    for job in jobs:
        wanted = job_requirements(job, job_skills[job.pk])
        met = [item for item in wanted if any(row.skill_id in held for row in item.rows)]
        # A shared soft skill or enough years alone does not make a job a suggestion.
        if all(item.is_soft for item in met):
            continue
        score = score_requirements(resume, job, wanted, held)
        if score.overall is None:
            continue
        suggestions.append({
            "job_id": job.pk,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "overall_score": score.overall,
            "experience": score.parts["experience"].explanation,
            "matched_skills": list(dict.fromkeys(
                held[row.skill_id] for item in met for row in item.rows if row.skill_id in held)),
            "missing_required": [item.name for item in wanted if item.is_required and item not in met],
        })
    suggestions.sort(key=lambda item: (-item["overall_score"], item["title"].lower(), str(item["job_id"])))
    return {"open_jobs": len(jobs), "suitable_jobs": len(suggestions), "results": suggestions[:MAX_SUGGESTIONS]}
