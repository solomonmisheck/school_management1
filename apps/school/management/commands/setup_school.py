"""Load the Kenyan CBC defaults: grade levels, learning areas, performance
levels, a daily bell schedule and an academic year with three terms.

Safe to run more than once: existing records are left as they are.
Term dates are typical Ministry of Education dates; adjust them each year
in the setup panel (Academic years) to match the official calendar.
"""
import datetime

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.grades.models import GradeBand, GradingScheme
from apps.school.models import AcademicYear, GradeLevel, Stage, Subject, Term
from apps.timetable.models import Period

GRADE_LEVELS = [
    ("PP1", Stage.PRE_PRIMARY), ("PP2", Stage.PRE_PRIMARY),
    ("Grade 1", Stage.LOWER_PRIMARY), ("Grade 2", Stage.LOWER_PRIMARY), ("Grade 3", Stage.LOWER_PRIMARY),
    ("Grade 4", Stage.UPPER_PRIMARY), ("Grade 5", Stage.UPPER_PRIMARY), ("Grade 6", Stage.UPPER_PRIMARY),
    ("Grade 7", Stage.JUNIOR), ("Grade 8", Stage.JUNIOR), ("Grade 9", Stage.JUNIOR),
    ("Grade 10", Stage.SENIOR), ("Grade 11", Stage.SENIOR), ("Grade 12", Stage.SENIOR),
]

# CBC learning areas across pre-primary to senior school.
SUBJECTS = [
    ("Language Activities", "LANG"), ("Mathematical Activities", "MACT"),
    ("Environmental Activities", "ENVA"), ("Creative Activities", "CRTA"),
    ("English", "ENG"), ("Kiswahili", "KIS"), ("Mathematics", "MAT"),
    ("Indigenous Language", "IND"), ("Christian Religious Education", "CRE"),
    ("Islamic Religious Education", "IRE"), ("Hindu Religious Education", "HRE"),
    ("Science and Technology", "SCT"), ("Agriculture and Nutrition", "AGN"),
    ("Social Studies", "SST"), ("Creative Arts", "CA"),
    ("Integrated Science", "ISC"), ("Pre-Technical Studies", "PTS"),
    ("Creative Arts and Sports", "CAS"),
    ("Community Service Learning", "CSL"), ("Physical Education", "PE"),
    ("Biology", "BIO"), ("Chemistry", "CHE"), ("Physics", "PHY"),
    ("Business Studies", "BST"), ("Computer Science", "CSC"),
    ("History and Citizenship", "HSC"), ("Geography", "GEO"),
]

# Percentages are the lowest score in each band. Confirm against current KNEC guidance.
GRADE_BANDS = [
    (GradingScheme.FOUR_LEVEL, "EE", "Exceeding Expectations", 75, 4),
    (GradingScheme.FOUR_LEVEL, "ME", "Meeting Expectations", 50, 3),
    (GradingScheme.FOUR_LEVEL, "AE", "Approaching Expectations", 25, 2),
    (GradingScheme.FOUR_LEVEL, "BE", "Below Expectations", 0, 1),
    (GradingScheme.EIGHT_LEVEL, "EE1", "Exceeding Expectations 1", 90, 8),
    (GradingScheme.EIGHT_LEVEL, "EE2", "Exceeding Expectations 2", 75, 7),
    (GradingScheme.EIGHT_LEVEL, "ME1", "Meeting Expectations 1", 58, 6),
    (GradingScheme.EIGHT_LEVEL, "ME2", "Meeting Expectations 2", 41, 5),
    (GradingScheme.EIGHT_LEVEL, "AE1", "Approaching Expectations 1", 31, 4),
    (GradingScheme.EIGHT_LEVEL, "AE2", "Approaching Expectations 2", 21, 3),
    (GradingScheme.EIGHT_LEVEL, "BE1", "Below Expectations 1", 11, 2),
    (GradingScheme.EIGHT_LEVEL, "BE2", "Below Expectations 2", 0, 1),
]

# (number, start, end, label). Breaks are numbered from 101 so lessons keep 1, 2, 3 …
PERIODS = [
    (1, "08:00", "08:40", ""), (2, "08:40", "09:20", ""), (101, "09:20", "09:40", "Short break"),
    (3, "09:40", "10:20", ""), (4, "10:20", "11:00", ""), (102, "11:00", "11:30", "Tea break"),
    (5, "11:30", "12:10", ""), (6, "12:10", "12:50", ""), (103, "12:50", "14:00", "Lunch"),
    (7, "14:00", "14:40", ""), (8, "14:40", "15:20", ""),
]

# Typical Kenyan school calendar: (term, start month/day, end month/day).
TERM_DATES = [(1, (1, 5), (4, 2)), (2, (4, 27), (7, 31)), (3, (8, 24), (10, 30))]


def hhmm(value):
    return datetime.time.fromisoformat(value)


class Command(BaseCommand):
    help = "Load Kenyan CBC defaults: grade levels, learning areas, performance levels, periods and an academic year."

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=timezone.localdate().year, help="Academic year to create (default: this calendar year)")

    @transaction.atomic
    def handle(self, *args, year, **options):
        for order, (name, stage) in enumerate(GRADE_LEVELS, start=1):
            GradeLevel.objects.get_or_create(name=name, defaults={"order": order, "stage": stage})
        for name, code in SUBJECTS:
            Subject.objects.get_or_create(code=code, defaults={"name": name})
        for scheme, code, label, min_score, points in GRADE_BANDS:
            GradeBand.objects.get_or_create(scheme=scheme, code=code, defaults={"label": label, "min_score": min_score, "points": points})
        for number, start, end, label in PERIODS:
            Period.objects.get_or_create(number=number, defaults={"start_time": hhmm(start), "end_time": hhmm(end), "label": label})

        academic_year, created = AcademicYear.objects.get_or_create(
            name=str(year),
            defaults={"start_date": datetime.date(year, 1, 1), "end_date": datetime.date(year, 11, 30)},
        )
        if not AcademicYear.objects.filter(is_current=True).exists():
            academic_year.is_current = True
            academic_year.save()
        for number, (sm, sd), (em, ed) in TERM_DATES:
            Term.objects.get_or_create(
                academic_year=academic_year, number=number,
                defaults={"start_date": datetime.date(year, sm, sd), "end_date": datetime.date(year, em, ed)},
            )
        self.stdout.write(self.style.SUCCESS(
            f"School defaults loaded. Academic year {year} {'created' if created else 'already existed'}. "
            "Check term dates in the setup panel."
        ))
