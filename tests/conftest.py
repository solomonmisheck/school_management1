import datetime

import pytest
from django.core.management import call_command

from apps.accounts.models import Role, User
from apps.school.models import AcademicYear, ClassSection, Enrollment, GradeLevel, Student, Subject, TeachingAssignment, Term

PASSWORD = "TestPass2026!"


@pytest.fixture(autouse=True)
def fast_passwords(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def school(db):
    """A small school: one year, one class with two learners, one user per role."""
    call_command("setup_school", year=2026, verbosity=0)
    year = AcademicYear.objects.get(name="2026")
    year.is_current = True
    year.save()

    def make(email, role, first="Test"):
        return User.objects.create_user(email=email, password=PASSWORD, role=role, first_name=first, last_name=role.title())

    users = {
        "admin": make("admin@t.test", Role.ADMIN),
        "deputy": make("deputy@t.test", Role.DEPUTY),
        "teacher": make("teacher@t.test", Role.TEACHER),
        "other_teacher": make("other@t.test", Role.TEACHER),
        "bursar": make("bursar@t.test", Role.BURSAR),
        "parent": make("parent@t.test", Role.PARENT),
        "other_parent": make("otherparent@t.test", Role.PARENT),
        "student": make("student@t.test", Role.STUDENT),
    }
    grade5 = GradeLevel.objects.get(name="Grade 5")
    section = ClassSection.objects.create(academic_year=year, grade_level=grade5, name="East", class_teacher=users["teacher"], room="5E")
    other_section = ClassSection.objects.create(academic_year=year, grade_level=grade5, name="West", class_teacher=users["other_teacher"])
    maths = Subject.objects.get(code="MAT")
    TeachingAssignment.objects.create(section=section, subject=maths, teacher=users["teacher"])

    amani = Student.objects.create(admission_no="1001", first_name="Amani", last_name="Mwangi", gender="F", user=users["student"])
    brian = Student.objects.create(admission_no="1002", first_name="Brian", last_name="Kiptoo", gender="M")
    other = Student.objects.create(admission_no="1003", first_name="Chebet", last_name="Rono", gender="F")
    amani.guardians.add(users["parent"])
    other.guardians.add(users["other_parent"])
    for s in (amani, brian):
        Enrollment.objects.create(student=s, section=section, academic_year=year)
    Enrollment.objects.create(student=other, section=other_section, academic_year=year)

    return {
        "year": year, "term": Term.objects.get(academic_year=year, number=3), "section": section,
        "other_section": other_section, "maths": maths, "amani": amani, "brian": brian, "other": other,
        "grade5": grade5, **users,
    }


@pytest.fixture
def login(client):
    def _login(user):
        client.force_login(user)
        return client

    return _login


@pytest.fixture
def school_day():
    return datetime.date(2026, 9, 15)  # a Tuesday in Term 3
