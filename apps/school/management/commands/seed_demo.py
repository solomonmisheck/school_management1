"""Fill the database with sample data for trying the system.

Creates one account per role, three classes with students, a timetable,
assessments with scores, two weeks of attendance, fees and announcements.
Every demo account uses the same password, printed at the end.
Run it only on a development database.
"""
import datetime
import random
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.announcements.models import Announcement
from apps.attendance.models import AttendanceRecord
from apps.fees.models import FeeStructure, Payment
from apps.fees.services import generate_invoices
from apps.grades.models import Assessment, ReportCard, Score
from apps.school.models import AcademicYear, ClassSection, Enrollment, GradeLevel, Student, Subject, TeachingAssignment, Term
from apps.timetable.models import Period, TimetableSlot

FIRST = ["Amani", "Brian", "Chebet", "Daniel", "Esther", "Faith", "George", "Hannah", "Ian", "Joy", "Kevin", "Lilian",
         "Moses", "Njeri", "Otieno", "Purity", "Quincy", "Rose", "Samuel", "Tabitha", "Victor", "Wanjiru", "Yusuf", "Zawadi"]
LAST = ["Mwangi", "Ochieng", "Kiptoo", "Wambui", "Atieno", "Kamau", "Mutua", "Akinyi", "Njoroge", "Wekesa", "Omondi", "Chepkoech"]

SECTION_SUBJECTS = {
    "Grade 5": ["ENG", "KIS", "MAT", "SCT", "SST", "AGN", "CA", "CRE"],
    "Grade 8": ["ENG", "KIS", "MAT", "ISC", "PTS", "SST", "AGN", "CAS", "CRE"],
}
FEES = {"Grade 5": [("Tuition", 12000), ("Lunch", 6500), ("Activity fee", 1500)],
        "Grade 8": [("Tuition", 15000), ("Lunch", 6500), ("Activity fee", 2000)]}


class Command(BaseCommand):
    help = "Load sample users, classes, students, grades, attendance and fees for a demo."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="DemoPass2026!", help="Password for every demo account")

    @transaction.atomic
    def handle(self, *args, password, **options):
        if User.objects.filter(email="admin@demo.school").exists():
            raise CommandError("Demo data is already loaded.")
        random.seed(42)
        call_command("setup_school", stdout=self.stdout)
        year = AcademicYear.current()
        term = Term.current()
        today = timezone.localdate()

        def user(email, first, last, role):
            return User.objects.create_user(email=email, password=password, first_name=first, last_name=last, role=role, phone="0712 000 000")

        user("admin@demo.school", "Grace", "Admin", Role.ADMIN)
        bursar = user("bursar@demo.school", "Peter", "Njuguna", Role.BURSAR)
        user("deputy@demo.school", "Ruth", "Kariuki", Role.DEPUTY)
        t1 = user("achieng@demo.school", "Mary", "Achieng", Role.TEACHER)
        t2 = user("otieno@demo.school", "James", "Otieno", Role.TEACHER)
        t3 = user("wanjiru@demo.school", "Lucy", "Wanjiru", Role.TEACHER)
        parent1 = user("parent@demo.school", "Agnes", "Mwangi", Role.PARENT)
        parent2 = user("parent2@demo.school", "John", "Ochieng", Role.PARENT)

        g5 = GradeLevel.objects.get(name="Grade 5")
        g8 = GradeLevel.objects.get(name="Grade 8")
        sections = [
            ClassSection.objects.create(academic_year=year, grade_level=g5, name="East", class_teacher=t1, room="Room 5E"),
            ClassSection.objects.create(academic_year=year, grade_level=g5, name="West", class_teacher=t2, room="Room 5W"),
            ClassSection.objects.create(academic_year=year, grade_level=g8, name="East", class_teacher=t3, room="Room 8E"),
        ]
        teachers = [t1, t2, t3]

        # Students: 8 per class.
        n = 0
        students_by_section = {}
        for section in sections:
            students_by_section[section] = []
            for _ in range(8):
                n += 1
                s = Student.objects.create(
                    admission_no=f"{2000 + n}", first_name=FIRST[(n - 1) % len(FIRST)], last_name=LAST[(n * 7) % len(LAST)],
                    gender=random.choice(["F", "M"]), date_of_birth=datetime.date(2016 if section.grade_level == g5 else 2013, random.randint(1, 12), random.randint(1, 28)),
                )
                Enrollment.objects.create(student=s, section=section, academic_year=year)
                students_by_section[section].append(s)
        first = students_by_section[sections[0]][0]
        first.first_name, first.last_name = "Amani", "Mwangi"
        first.save()
        first.guardians.add(parent1)
        sibling = students_by_section[sections[2]][0]
        sibling.last_name = "Mwangi"
        sibling.save()
        sibling.guardians.add(parent1)
        students_by_section[sections[1]][0].guardians.add(parent2)

        student_user = user("student@demo.school", first.first_name, first.last_name, Role.STUDENT)
        first.user = student_user
        first.save()

        # Teaching assignments: subjects rotate across the three teachers.
        for section in sections:
            codes = SECTION_SUBJECTS[section.grade_level.name]
            for i, code in enumerate(codes):
                TeachingAssignment.objects.create(section=section, subject=Subject.objects.get(code=code), teacher=teachers[i % 3])

        # Timetable: fill each lesson period, rotating subjects; skip clashes.
        lessons = list(Period.objects.filter(label=""))
        for section in sections:
            assignments = list(section.teaching_assignments.all())
            for day in range(1, 6):
                for p_index, period in enumerate(lessons):
                    a = assignments[(day + p_index) % len(assignments)]
                    busy = TimetableSlot.objects.filter(day=day, period=period, teacher=a.teacher).exists()
                    if not busy:
                        TimetableSlot.objects.create(section=section, day=day, period=period, subject=a.subject, teacher=a.teacher, room=section.room)

        # Assessments and scores for the current term.
        for section in sections:
            for a in section.teaching_assignments.all():
                for name, kind, max_score, weight, offset in [("Opener exam", "opener", 50, 1, 5), ("CAT 1", "assignment", 30, 1, 25), ("Mid-term exam", "midterm", 100, 2, 45)]:
                    when = min(term.start_date + datetime.timedelta(days=offset), today)
                    assessment = Assessment.objects.create(section=section, subject=a.subject, term=term, name=name, kind=kind,
                                                           max_score=max_score, weight=weight, date=when, created_by=a.teacher)
                    for st in students_by_section[section]:
                        ability = 0.45 + (st.id * 37 % 50) / 100
                        pct = max(0.05, min(1.0, random.gauss(ability, 0.1)))
                        Score.objects.create(assessment=assessment, student=st, score=Decimal(round(pct * max_score)), entered_by=a.teacher)
        for st in students_by_section[sections[0]]:
            ReportCard.objects.create(student=st, term=term, published=True, published_at=timezone.now(),
                                      class_teacher_comment="Works hard and participates well in class.")

        # Attendance: the last 10 school days up to today (or the term's end).
        day = min(today, term.end_date)
        days = []
        while len(days) < 10 and day >= term.start_date:
            if day.weekday() < 5:
                days.append(day)
            day -= datetime.timedelta(days=1)
        for d in days:
            for section in sections:
                for st in students_by_section[section]:
                    status = random.choices(["P", "A", "L", "E"], weights=[90, 4, 4, 2])[0]
                    AttendanceRecord.objects.create(student=st, section=section, date=d, status=status, marked_by=section.class_teacher)

        # Fees: structure, invoices and some payments.
        for grade_name, lines in FEES.items():
            grade = GradeLevel.objects.get(name=grade_name)
            for name, amount in lines:
                FeeStructure.objects.create(term=term, grade_level=grade, name=name, amount=amount)
        generate_invoices(term, bursar, due_date=term.start_date + datetime.timedelta(days=30))
        for i, st in enumerate(Student.objects.all()):
            if i % 4 == 3:
                continue  # some families haven't paid yet
            total = sum(line.amount for inv in st.invoices.all() for line in inv.lines.all())
            share = Decimal(1) if i % 4 == 0 else Decimal("0.6")
            Payment.objects.create(student=st, amount=(total * share).quantize(Decimal("1")), paid_on=min(term.start_date + datetime.timedelta(days=10 + i), today),
                                   method=Payment.Method.MPESA, reference=f"SDK{1000 + i}XYZ", received_by=bursar)

        Announcement.objects.create(title="End-of-term exams start next week", body="Exams run Monday to Thursday. Learners should come with all stationery.",
                                    author=User.objects.get(email="admin@demo.school"))
        Announcement.objects.create(title="Grade 5 East: science project due Friday", body="Bring your plant growth charts to class.",
                                    audience=Announcement.Audience.SECTION, section=sections[0], author=t1)

        self.stdout.write(self.style.SUCCESS("Demo data loaded. Sign in with any of these accounts:"))
        for email in ["admin@demo.school", "deputy@demo.school", "bursar@demo.school", "achieng@demo.school", "parent@demo.school", "student@demo.school"]:
            self.stdout.write(f"  {email}")
        self.stdout.write(f"Password for all: {password}")
