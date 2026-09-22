from django.db import models
from django.conf import settings
from core.models.base import TimeStampedUUIDModel
from apps.skills.models import Skill
from pgvector.django import VectorField, HnswIndex
from ai.embeddings.config import EMBEDDING_DIMENSION

class InterviewDifficulty(models.TextChoices):
    INTERN = 'INTERN', 'Intern'
    JUNIOR = 'JUNIOR', 'Junior'
    MID_LEVEL = 'MID_LEVEL', 'Mid Level'
    SENIOR = 'SENIOR', 'Senior'
    STAFF_LEAD = 'STAFF_LEAD', 'Staff/Lead'

class JobDescription(TimeStampedUUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='job_descriptions')
    title = models.CharField(max_length=200)
    company = models.CharField(max_length=150, blank=True, null=True)
    location = models.CharField(max_length=150, blank=True, null=True)
    seniority_level = models.CharField(
        max_length=50,
        choices=InterviewDifficulty.choices,
        default=InterviewDifficulty.MID_LEVEL
    )
    
    raw_text = models.TextField()
    parsed_requirements = models.JSONField(blank=True, null=True)
    min_years_experience = models.DecimalField(max_digits=4, decimal_places=1, default=0.0)
    salary_range = models.CharField(max_length=100, blank=True, null=True)
    
    # Embedding for vector similarity
    embedding = VectorField(dimensions=EMBEDDING_DIMENSION, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['title']),
            HnswIndex(
                name='jobs_embedding_hnsw',
                fields=['embedding'],
                m=16,
                ef_construction=64,
                opclasses=['vector_cosine_ops']
            )
        ]

    def __str__(self):
        return self.title

class JobSkill(TimeStampedUUIDModel):
    job_description = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name='job_skills')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='job_mentions')
    is_required = models.BooleanField(default=True)
    importance_weight = models.DecimalField(max_digits=3, decimal_places=2, default=1.00)
    minimum_years = models.DecimalField(max_digits=4, decimal_places=1, default=0.0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['job_description', 'skill'], name='uq_job_skill')
        ]
        indexes = [
            models.Index(fields=['job_description']),
            models.Index(fields=['skill']),
        ]

    def __str__(self):
        return f"{self.job_description.title} - {self.skill.name}"
