from django.db import models
from django.conf import settings
from core.models.base import TimeStampedUUIDModel
from apps.skills.models import Skill
from pgvector.django import VectorField, HnswIndex
from ai.embeddings.config import EMBEDDING_DIMENSION

class ParsingStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    PROCESSING = 'PROCESSING', 'Processing'
    COMPLETED = 'COMPLETED', 'Completed'
    FAILED = 'FAILED', 'Failed'

class Resume(TimeStampedUUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='resumes')
    file_name = models.CharField(max_length=255)
    storage_url = models.TextField()
    file_size_bytes = models.BigIntegerField()
    mime_type = models.CharField(max_length=100)
    
    status = models.CharField(
        max_length=50, 
        choices=ParsingStatus.choices,
        default=ParsingStatus.PENDING
    )
    
    raw_text = models.TextField(blank=True, null=True)
    parsed_json = models.JSONField(blank=True, null=True)
    
    ats_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    formatting_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    keyword_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    suggestions = models.JSONField(default=list, blank=True)
    
    # Embedding for vector similarity
    embedding = VectorField(dimensions=EMBEDDING_DIMENSION, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['status']),
            HnswIndex(
                name='resumes_embedding_hnsw',
                fields=['embedding'],
                m=16,
                ef_construction=64,
                opclasses=['vector_cosine_ops']
            )
        ]

    def __str__(self):
        return f"{self.user.email} - {self.file_name}"

class ResumeSkill(TimeStampedUUIDModel):
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='resume_skills')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='resume_mentions')
    years_of_experience = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    proficiency_level = models.CharField(max_length=50, blank=True, null=True)
    source_context = models.TextField(blank=True, null=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['resume', 'skill'], name='uq_resume_skill')
        ]
        indexes = [
            models.Index(fields=['resume']),
            models.Index(fields=['skill']),
        ]

    def __str__(self):
        return f"{self.resume.id} - {self.skill.name}"
