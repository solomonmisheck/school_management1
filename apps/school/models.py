"""School structure for a Kenyan CBC school.

The academic year follows the calendar year (January to November) and has
three terms. Grade levels run PP1, PP2, Grade 1 to Grade 12, grouped into
the CBC stages used for grading and reporting.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class AcademicYear(models.Model):
    name = models.CharField(max_length=20, unique=True, help_text="e.g. 2027")
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            raise ValidationError("The year must end after it starts.")

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            AcademicYear.objects.exclude(pk=self.pk).update(is_current=False)

    @classmethod
    def current(cls):
        return cls.objects.filter(is_current=True).first() or cls.objects.first()


class Term(models.Model):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name="terms")
    number = models.PositiveSmallIntegerField(choices=[(1, "Term 1"), (2, "Term 2"), (3, "Term 3")])
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["academic_year__start_date", "number"]
        unique_together = [("academic_year", "number")]

    def __str__(self):
        return f"Term {self.number} {self.academic_year.name}"

    def clean(self):
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            raise ValidationError("The term must end after it starts.")

    @classmethod
    def current(cls):
        """Within the current academic year: the term containing today, else the latest
        term that has started (during a holiday), else the year's first term."""
        today = timezone.localdate()
        year = AcademicYear.current()
        terms = cls.objects.filter(academic_year=year) if year else cls.objects.all()
        return (
            terms.filter(start_date__lte=today, end_date__gte=today).first()
            or terms.filter(start_date__lte=today).order_by("-start_date").first()
            or terms.order_by("start_date").first()
        )


class Stage(models.TextChoices):
    PRE_PRIMARY = "pre_primary", "Pre-primary (PP1–PP2)"
    LOWER_PRIMARY = "lower_primary", "Lower primary (Grades 1–3)"
    UPPER_PRIMARY = "upper_primary", "Upper primary (Grades 4–6)"
    JUNIOR = "junior", "Junior school (Grades 7–9)"
    SENIOR = "senior", "Senior school (Grades 10–12)"


class GradeLevel(models.Model):
    name = models.CharField(max_length=30, unique=True, help_text="e.g. PP1, Grade 5")
    order = models.PositiveSmallIntegerField(unique=True, help_text="Sort order: PP1 = 1, PP2 = 2, Grade 1 = 3 …")
    stage = models.CharField(max_length=20, choices=Stage.choices)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class Subject(models.Model):
    """A learning area, e.g. Mathematics, Kiswahili, Integrated Science."""

    name = models.CharField(max_length=80, unique=True)
    code = models.CharField(max_length=10, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ClassSection(models.Model):
    """A stream within a grade for one academic year, e.g. Grade 5 East."""

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name="sections")
    grade_level = models.ForeignKey(GradeLevel, on_delete=models.PROTECT, related_name="sections")
    name = models.CharField(max_length=30, help_text="Stream name, e.g. East, B")
    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="homeroom_sections", limit_choices_to={"role__in": ["teacher", "deputy"]},
    )
    room = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["grade_level__order", "name"]
        unique_together = [("academic_year", "grade_level", "name")]

    def __str__(self):
        return f"{self.grade_level.name} {self.name}"

    def active_students(self):
        return Student.objects.filter(enrollments__section=self, status=Student.Status.ACTIVE).order_by("first_name", "last_name")


class TeachingAssignment(models.Model):
    section = models.ForeignKey(ClassSection, on_delete=models.CASCADE, related_name="teaching_assignments")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="teaching_assignments")
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="teaching_assignments",
        limit_choices_to={"role__in": ["teacher", "deputy"]},
    )

    class Meta:
        unique_together = [("section", "subject")]
        ordering = ["section", "subject"]

    def __str__(self):
        return f"{self.subject} – {self.section} ({self.teacher})"


class Student(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        TRANSFERRED = "transferred", "Transferred"
        GRADUATED = "graduated", "Graduated"
        ARCHIVED = "archived", "Archived"

    class Gender(models.TextChoices):
        FEMALE = "F", "Female"
        MALE = "M", "Male"

    admission_no = models.CharField("Admission no.", max_length=20, unique=True)
    upi = models.CharField("UPI / Assessment no.", max_length=30, blank=True, help_text="NEMIS UPI or KNEC assessment number")
    first_name = models.CharField(max_length=60)
    middle_name = models.CharField(max_length=60, blank=True)
    last_name = models.CharField(max_length=60)
    gender = models.CharField(max_length=1, choices=Gender.choices)
    date_of_birth = models.DateField(null=True, blank=True)
    admission_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="student_profile", limit_choices_to={"role": "student"},
        help_text="Optional login for the student",
    )
    guardians = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="children", limit_choices_to={"role": "parent"},
    )
    medical_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        return " ".join(p for p in [self.first_name, self.middle_name, self.last_name] if p)

    @property
    def initials(self):
        return f"{self.first_name[:1]}{self.last_name[:1]}".upper()

    def current_enrollment(self):
        year = AcademicYear.current()
        return self.enrollments.select_related("section__grade_level").filter(academic_year=year).first()

    def current_section(self):
        enrollment = self.current_enrollment()
        return enrollment.section if enrollment else None


class Enrollment(models.Model):
    """A student's place in one class section for one academic year."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="enrollments")
    section = models.ForeignKey(ClassSection, on_delete=models.PROTECT, related_name="enrollments")
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name="enrollments")

    class Meta:
        unique_together = [("student", "academic_year")]
        ordering = ["-academic_year__start_date"]

    def __str__(self):
        return f"{self.student} in {self.section} ({self.academic_year})"

    def clean(self):
        if self.section_id and self.academic_year_id and self.section.academic_year_id != self.academic_year_id:
            raise ValidationError("The class section belongs to a different academic year.")

    def save(self, *args, **kwargs):
        if self.section_id and not self.academic_year_id:
            self.academic_year_id = self.section.academic_year_id
        super().save(*args, **kwargs)
