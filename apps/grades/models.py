"""Assessments, scores and report cards using CBC performance levels.

Scores are stored as marks out of each assessment's maximum. Term averages
are percentages, converted to a performance level with GradeBand. Bands are
editable in the setup panel, so the school can match current KNEC guidance.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.school.models import Stage


class GradingScheme(models.TextChoices):
    FOUR_LEVEL = "cbc4", "CBC 4-level (EE, ME, AE, BE)"
    EIGHT_LEVEL = "cbc8", "CBC 8-level (EE1 to BE2)"


# Which scheme each CBC stage uses.
STAGE_SCHEME = {
    Stage.PRE_PRIMARY: GradingScheme.FOUR_LEVEL,
    Stage.LOWER_PRIMARY: GradingScheme.FOUR_LEVEL,
    Stage.UPPER_PRIMARY: GradingScheme.FOUR_LEVEL,
    Stage.JUNIOR: GradingScheme.EIGHT_LEVEL,
    Stage.SENIOR: GradingScheme.EIGHT_LEVEL,
}


class GradeBand(models.Model):
    scheme = models.CharField(max_length=10, choices=GradingScheme.choices)
    code = models.CharField(max_length=5, help_text="e.g. EE, ME1")
    label = models.CharField(max_length=60, help_text="e.g. Exceeding Expectations")
    min_score = models.DecimalField(max_digits=5, decimal_places=2, help_text="Lowest percentage in this band")
    points = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["scheme", "-min_score"]
        unique_together = [("scheme", "code")]

    def __str__(self):
        return f"{self.code} – {self.label}"

    @classmethod
    def for_score(cls, percentage, stage):
        if percentage is None:
            return None
        scheme = STAGE_SCHEME.get(stage, GradingScheme.FOUR_LEVEL)
        return cls.objects.filter(scheme=scheme, min_score__lte=percentage).order_by("-min_score").first()


class Assessment(models.Model):
    class Kind(models.TextChoices):
        OPENER = "opener", "Opener exam"
        MIDTERM = "midterm", "Mid-term exam"
        ENDTERM = "endterm", "End-term exam"
        ASSIGNMENT = "assignment", "Assignment"
        PROJECT = "project", "Project"
        PRACTICAL = "practical", "Practical / observation"

    section = models.ForeignKey("school.ClassSection", on_delete=models.CASCADE, related_name="assessments")
    subject = models.ForeignKey("school.Subject", on_delete=models.PROTECT, related_name="assessments")
    term = models.ForeignKey("school.Term", on_delete=models.PROTECT, related_name="assessments")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ASSIGNMENT)
    max_score = models.DecimalField(max_digits=6, decimal_places=2, default=100, validators=[MinValueValidator(Decimal("1"))])
    weight = models.DecimalField(
        max_digits=5, decimal_places=2, default=1, validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Relative weight in the term average, e.g. 1 for a quiz, 3 for an end-term exam",
    )
    date = models.DateField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["date", "id"]

    def __str__(self):
        return f"{self.name} ({self.subject}, {self.section})"


class Score(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="scores")
    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="scores")
    score = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("assessment", "student")]

    def clean(self):
        if self.score is not None and self.assessment_id and self.score > self.assessment.max_score:
            raise ValidationError(f"Score can't be more than {self.assessment.max_score}.")

    @property
    def percentage(self):
        return self.score / self.assessment.max_score * 100


class ReportCard(models.Model):
    """Comments and publish state for one student's term report."""

    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="report_cards")
    term = models.ForeignKey("school.Term", on_delete=models.PROTECT, related_name="report_cards")
    class_teacher_comment = models.TextField(blank=True)
    head_teacher_comment = models.TextField(blank=True)
    published = models.BooleanField(default=False, help_text="Parents and students see only published report cards")
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("student", "term")]

    def __str__(self):
        return f"Report card: {self.student}, {self.term}"
