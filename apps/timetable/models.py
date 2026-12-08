from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Period(models.Model):
    number = models.PositiveSmallIntegerField(unique=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    label = models.CharField(max_length=30, blank=True, help_text="e.g. Break, Lunch. Leave blank for a lesson.")

    class Meta:
        ordering = ["start_time"]

    def __str__(self):
        return self.label or f"Lesson {self.number}"

    @property
    def is_break(self):
        return bool(self.label)


class Day(models.IntegerChoices):
    MONDAY = 1, "Monday"
    TUESDAY = 2, "Tuesday"
    WEDNESDAY = 3, "Wednesday"
    THURSDAY = 4, "Thursday"
    FRIDAY = 5, "Friday"


class TimetableSlot(models.Model):
    section = models.ForeignKey("school.ClassSection", on_delete=models.CASCADE, related_name="timetable")
    day = models.PositiveSmallIntegerField(choices=Day.choices)
    period = models.ForeignKey(Period, on_delete=models.CASCADE, related_name="slots")
    subject = models.ForeignKey("school.Subject", on_delete=models.PROTECT)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, limit_choices_to={"role__in": ["teacher", "deputy"]})
    room = models.CharField(max_length=30, blank=True)

    class Meta:
        unique_together = [("section", "day", "period")]
        ordering = ["day", "period__start_time"]

    def __str__(self):
        return f"{self.section} {self.get_day_display()} {self.period}: {self.subject}"

    def clean(self):
        if not (self.section_id and self.period_id and self.day):
            return
        if self.period.is_break:
            raise ValidationError("Lessons can't be placed in a break period.")
        same_time = TimetableSlot.objects.filter(
            day=self.day, period=self.period, section__academic_year=self.section.academic_year,
        ).exclude(pk=self.pk)
        if self.teacher_id and same_time.filter(teacher=self.teacher).exists():
            clash = same_time.filter(teacher=self.teacher).first()
            raise ValidationError(f"{self.teacher} already teaches {clash.section} at this time.")
        if self.room and same_time.filter(room__iexact=self.room).exists():
            clash = same_time.filter(room__iexact=self.room).first()
            raise ValidationError(f"Room {self.room} is already used by {clash.section} at this time.")
