from django.db import models
from core.models.base import TimeStampedUUIDModel
from pgvector.django import VectorField, HnswIndex
from ai.embeddings.config import EMBEDDING_DIMENSION

class SkillCategory(models.TextChoices):
    PROGRAMMING_LANGUAGE = 'PROGRAMMING_LANGUAGE', 'Programming Language'
    FRAMEWORK = 'FRAMEWORK', 'Framework'
    DATABASE = 'DATABASE', 'Database'
    CLOUD_INFRASTRUCTURE = 'CLOUD_INFRASTRUCTURE', 'Cloud/Infrastructure'
    DEVOPS_TOOL = 'DEVOPS_TOOL', 'DevOps Tool'
    DATA_SCIENCE_AI = 'DATA_SCIENCE_AI', 'Data Science & AI'
    TESTING = 'TESTING', 'Testing'
    ARCHITECTURE = 'ARCHITECTURE', 'Architecture'
    METHODOLOGY = 'METHODOLOGY', 'Methodology'
    SOFT_SKILL = 'SOFT_SKILL', 'Soft Skill'

class Skill(TimeStampedUUIDModel):
    name = models.CharField(max_length=120, unique=True)
    canonical_name = models.CharField(max_length=120)
    category = models.CharField(
        max_length=50, 
        choices=SkillCategory.choices,
        default=SkillCategory.PROGRAMMING_LANGUAGE
    )
    aliases = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True, null=True)
    
    # Store embedding directly on the skill
    embedding = VectorField(dimensions=EMBEDDING_DIMENSION, null=True, blank=True)
    
    # Added a simple self-referential parent field for hierarchy if needed (as authorized in prompt)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='sub_skills')

    class Meta:
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['category']),
            HnswIndex(
                name='skills_embedding_hnsw',
                fields=['embedding'],
                m=16,
                ef_construction=64,
                opclasses=['vector_cosine_ops']
            )
        ]

    def __str__(self):
        return self.name
