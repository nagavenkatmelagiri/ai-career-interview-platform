from django.conf import settings
from django.db import models

from apps.jobs.models import JobDescription
from apps.resumes.models import Resume
from core.models.base import TimeStampedUUIDModel


class ApplicationStatus(models.TextChoices):
    APPLIED = "APPLIED", "Applied"
    SHORTLISTED = "SHORTLISTED", "Shortlisted"
    REJECTED = "REJECTED", "Rejected"


class Application(TimeStampedUUIDModel):
    """One person's application for a shared job. While it exists, administrators can read its resume."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications")
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name="applications")
    job_description = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name="applications")
    status = models.CharField(max_length=20, choices=ApplicationStatus.choices, default=ApplicationStatus.APPLIED)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "job_description"], name="uq_application_user_job")]

    def __str__(self):
        return f"Application {self.id}"
