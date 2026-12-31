from django.conf import settings
from django.db import models

from core.models.base import TimeStampedUUIDModel


class PracticeArea(models.TextChoices):
    APTITUDE = "APTITUDE", "Aptitude"
    DATABASE = "DATABASE", "Database"


class PracticeQuestion(TimeStampedUUIDModel):
    """A multiple-choice question that every user can be asked."""

    # Names a question of the starter list. Empty for the ones an administrator adds.
    code = models.CharField(max_length=50, unique=True, null=True, blank=True, editable=False)
    area = models.CharField(max_length=20, choices=PracticeArea.choices)
    topic = models.CharField(max_length=60)
    text = models.TextField()
    options = models.JSONField()  # A list of texts.
    correct = models.PositiveSmallIntegerField()  # The position in `options`, from 0.
    explanation = models.TextField()
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [models.Index(fields=["area", "is_active"])]

    def __str__(self):
        return f"{self.area}: {self.text[:60]}"


class PracticeTest(TimeStampedUUIDModel):
    """One test of one person. It keeps its own copy of the questions, so later edits do not change it."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="practice_tests")
    area = models.CharField(max_length=20, choices=PracticeArea.choices)
    questions = models.JSONField()  # A list of {topic, text, options, correct, explanation}.
    answers = models.JSONField(default=list, blank=True)  # The chosen position for each question, or null.
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "area"], condition=models.Q(submitted_at__isnull=True), name="uq_open_practice_test"),
        ]

    def __str__(self):
        return f"{self.area} test {self.id}"
