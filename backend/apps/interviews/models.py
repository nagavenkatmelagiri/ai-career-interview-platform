from django.db import models
from django.conf import settings
from core.models.base import TimeStampedUUIDModel
from apps.resumes.models import Resume
from apps.jobs.models import JobDescription, InterviewDifficulty

class InterviewType(models.TextChoices):
    TECHNICAL = 'TECHNICAL', 'Technical'
    BEHAVIORAL = 'BEHAVIORAL', 'Behavioral'
    SYSTEM_DESIGN = 'SYSTEM_DESIGN', 'System Design'
    MIXED = 'MIXED', 'Mixed'

class InterviewStatus(models.TextChoices):
    SCHEDULED = 'SCHEDULED', 'Scheduled'
    IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
    COMPLETED = 'COMPLETED', 'Completed'
    ABANDONED = 'ABANDONED', 'Abandoned'

class InterviewSession(TimeStampedUUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='interview_sessions')
    resume = models.ForeignKey(Resume, on_delete=models.SET_NULL, null=True, blank=True, related_name='interview_sessions')
    job_description = models.ForeignKey(JobDescription, on_delete=models.SET_NULL, null=True, blank=True, related_name='interview_sessions')
    
    interview_type = models.CharField(
        max_length=50,
        choices=InterviewType.choices,
        default=InterviewType.TECHNICAL
    )
    difficulty = models.CharField(
        max_length=50,
        choices=InterviewDifficulty.choices,
        default=InterviewDifficulty.MID_LEVEL
    )
    status = models.CharField(
        max_length=50,
        choices=InterviewStatus.choices,
        default=InterviewStatus.SCHEDULED
    )
    
    total_turns = models.IntegerField(default=0)
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    technical_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    communication_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    feedback_summary = models.TextField(blank=True, null=True)
    detailed_report = models.JSONField(default=dict, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Session {self.id} for User {self.user_id}"

class InterviewTurn(TimeStampedUUIDModel):
    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name='turns')
    turn_order = models.IntegerField()
    
    question_text = models.TextField()
    target_competency = models.CharField(max_length=150, blank=True, null=True)
    expected_rubric = models.JSONField(default=dict, blank=True)
    
    audio_recording_url = models.TextField(blank=True, null=True)
    candidate_transcript = models.TextField(blank=True, null=True)
    duration_seconds = models.IntegerField(default=0)
    
    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    technical_depth_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    communication_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    star_breakdown = models.JSONField(default=dict, blank=True)
    feedback_json = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['session', 'turn_order'], name='uq_session_turn')
        ]
        indexes = [
            models.Index(fields=['session']),
        ]

    def __str__(self):
        return f"Session {self.session_id} - Turn {self.turn_order}"

class JobQuestion(TimeStampedUUIDModel):
    """An interview question that an administrator wrote for a shared job. Interviews keep their own copy."""

    job_description = models.ForeignKey(JobDescription, on_delete=models.CASCADE, related_name='interview_questions')
    kind = models.CharField(
        max_length=20, choices=[(kind.value, kind.label) for kind in (InterviewType.TECHNICAL, InterviewType.BEHAVIORAL)])
    topic = models.CharField(max_length=60)
    text = models.TextField()
    points = models.JSONField(default=list, blank=True)  # What a good technical answer says. Empty for a behavioural one.

    def __str__(self):
        return f"{self.kind}: {self.text[:60]}"
