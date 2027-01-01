"""Apply for shared jobs, and read the applications."""
from django.db import transaction
from django.db.models import DecimalField, OuterRef, Subquery

from apps.applications.models import Application
from apps.interviews.models import InterviewSession, InterviewStatus
from apps.jobs.models import JobDescription, JobVisibility
from apps.matching.models import MatchAnalysis
from apps.matching.services import MatchError, match_resume_to_job


def apply(user, resume_id, job_id) -> Application:
    """Apply with the user's own analyzed resume. Raises MatchError if that is not possible.

    It also saves a comparison, so the score that administrators see has a report the user can read.
    """
    if not user.email_confirmed:  # Administrators answer to this address, so it must belong to the applicant.
        raise MatchError("email_not_confirmed", "Confirm your email address first. We have sent you a link.")
    with transaction.atomic():
        # Locks the job, so two requests at once cannot both pass the check below.
        match_resume_to_job(user, resume_id, job_id)
        if JobDescription.objects.get(pk=job_id).visibility != JobVisibility.OPEN:
            raise MatchError("not_shared", "You added this job yourself, so there is nobody to apply to.")
        if Application.objects.filter(user=user, job_description_id=job_id).exists():
            raise MatchError("already_applied", "You have already applied for this job.")
        return Application.objects.create(user=user, resume_id=resume_id, job_description_id=job_id)


def with_results(applications):
    """Add the match score and the latest finished practice interview for the job, as administrators see them."""
    matches = MatchAnalysis.objects.filter(
        user=OuterRef("user"), resume=OuterRef("resume"), job_description=OuterRef("job_description"),
        is_deleted=False).order_by("created_at")
    interviews = InterviewSession.objects.filter(
        user=OuterRef("user"), job_description=OuterRef("job_description"), status=InterviewStatus.COMPLETED,
        is_deleted=False).order_by("-completed_at", "pk")
    return applications.annotate(
        match_score=Subquery(matches.values("overall_score")[:1], output_field=DecimalField()),
        interview_score=Subquery(interviews.values("technical_score")[:1], output_field=DecimalField()),
        interview_completed_at=Subquery(interviews.values("completed_at")[:1]),
    )
