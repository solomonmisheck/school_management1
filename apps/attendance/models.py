from django.conf import settings
from django.db import models


class AttendanceRecord(models.Model):
    """One student's daily attendance, taken by the class teacher."""

    class Status(models.TextChoices):
        PRESENT = "P", "Present"
        ABSENT = "A", "Absent"
        LATE = "L", "Late"
        EXCUSED = "E", "Excused"

    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="attendance")
    section = models.ForeignKey("school.ClassSection", on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    status = models.CharField(max_length=1, choices=Status.choices, default=Status.PRESENT)
    note = models.CharField(max_length=200, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("student", "date")]
        ordering = ["-date"]
        indexes = [models.Index(fields=["section", "date"])]

    def __str__(self):
        return f"{self.student} {self.date} {self.get_status_display()}"

    @classmethod
    def summary(cls, student, term):
        """Counts per status for a student within a term, plus the attendance rate."""
        records = cls.objects.filter(student=student, date__range=(term.start_date, term.end_date))
        counts = {s.value: 0 for s in cls.Status}
        for status in records.values_list("status", flat=True):
            counts[status] += 1
        total = sum(counts.values())
        attended = counts["P"] + counts["L"]
        return {
            "present": counts["P"], "absent": counts["A"], "late": counts["L"], "excused": counts["E"],
            "total": total, "rate": round(attended / total * 100, 1) if total else None,
        }
