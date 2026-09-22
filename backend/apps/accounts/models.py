from django.db import models
from django.contrib.auth.models import AbstractUser
from core.models.base import TimeStampedUUIDModel

class UserRole(models.TextChoices):
    CANDIDATE = 'CANDIDATE', 'Candidate'
    RECRUITER = 'RECRUITER', 'Recruiter'
    ADMIN = 'ADMIN', 'Admin'

class User(AbstractUser, TimeStampedUUIDModel):
    role = models.CharField(
        max_length=50,
        choices=UserRole.choices,
        default=UserRole.CANDIDATE
    )
    target_title = models.CharField(max_length=150, blank=True, null=True)
    
    # Using InterviewDifficulty from apps.jobs.models but to avoid circular imports, let's just define it here or reference it simply.
    # We will redefine the simple text choice here to prevent circular dependency, or put it in a core choices module.
    # For now, let's just use CharField with a max_length as it's a simple string reference for experience_level.
    experience_level = models.CharField(max_length=50, default='MID_LEVEL')
    
    # is_active is built-in to AbstractUser, as well as first_name, last_name, email, password.
