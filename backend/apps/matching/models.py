from django.db import models
from django.conf import settings
from core.models.base import TimeStampedUUIDModel
from apps.resumes.models import Resume
from apps.jobs.models import JobDescription

class MatchAnalysis(TimeStampedUUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='match_analyses')
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='matches')
    job_description = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name='matches')
    
    overall_score = models.DecimalField(max_digits=5, decimal_places=2)
    hard_skill_score = models.DecimalField(max_digits=5, decimal_places=2)
    soft_skill_score = models.DecimalField(max_digits=5, decimal_places=2)
    experience_score = models.DecimalField(max_digits=5, decimal_places=2)
    
    matched_skills = models.JSONField(default=list)
    adjacent_skills = models.JSONField(default=list)
    missing_skills = models.JSONField(default=list)
    learning_roadmap = models.JSONField(default=dict)

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['resume', 'job_description']),
        ]

    def __str__(self):
        return f"Match {self.id} for User {self.user_id}"
