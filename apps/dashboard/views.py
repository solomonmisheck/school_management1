from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.accounts.models import TEACHING_ROLES, Role, User
from apps.announcements.models import Announcement
from apps.attendance.models import AttendanceRecord
from apps.grades.models import ReportCard
from apps.grades.services import overall_average, term_results
from apps.school.models import AcademicYear, ClassSection, Student, Term
from apps.timetable.models import TimetableSlot


@login_required
def dashboard(request):
    user = request.user
    context = {
        "today": timezone.localdate(),
        "term": Term.current(),
        "announcements": Announcement.visible_to(user)[:4],
    }
    builder = {
        Role.ADMIN: admin_context, Role.DEPUTY: deputy_context, Role.TEACHER: teacher_context, Role.BURSAR: bursar_context,
        Role.PARENT: parent_context, Role.STUDENT: student_context,
    }[user.role]
    context.update(builder(request, context))
    template = "admin" if user.role == Role.DEPUTY else user.role
    return render(request, f"dashboard/{template}.html", context)


def attendance_today(sections, today):
    records = AttendanceRecord.objects.filter(date=today, section__in=sections)
    total = records.count()
    attended = records.filter(status__in=["P", "L"]).count()
    marked = set(records.values_list("section_id", flat=True))
    return {
        "rate": round(attended / total * 100, 1) if total else None,
        "unmarked": [s for s in sections if s.id not in marked],
    }


def admin_context(request, ctx):
    year = AcademicYear.current()
    sections = list(ClassSection.objects.filter(academic_year=year).select_related("grade_level", "class_teacher"))
    today = ctx["today"]
    by_grade = {}
    for r in AttendanceRecord.objects.filter(date=today, section__in=sections).select_related("section__grade_level"):
        g = by_grade.setdefault(r.section.grade_level, [0, 0])
        g[1] += 1
        g[0] += r.status in ("P", "L")
    grade_rates = [{"grade": g, "rate": round(a / t * 100)} for g, (a, t) in sorted(by_grade.items(), key=lambda x: x[0].order)]
    from apps.fees.services import term_collection

    is_school_day = today.weekday() < 5
    return {
        "students": Student.objects.filter(status=Student.Status.ACTIVE).count(),
        "section_count": len(sections),
        "teachers": User.objects.filter(role__in=TEACHING_ROLES, is_active=True).count(),
        "attendance": attendance_today(sections, today) if is_school_day else None,
        "grade_rates": grade_rates,
        "fees": term_collection(ctx["term"]) if ctx["term"] else None,
    }


def deputy_context(request, ctx):
    """School-wide overview like the admin's, plus the deputy's own lessons and class."""
    own = teacher_context(request, ctx)
    return {**admin_context(request, ctx), "lessons": own["lessons"], "homeroom": own["homeroom"]}


def teacher_context(request, ctx):
    user, today = request.user, ctx["today"]
    year = AcademicYear.current()
    homeroom = list(ClassSection.objects.filter(academic_year=year, class_teacher=user).select_related("grade_level"))
    lessons = TimetableSlot.objects.filter(teacher=user, day=today.isoweekday(), section__academic_year=year).select_related("section__grade_level", "subject", "period")
    return {
        "homeroom": homeroom,
        "attendance": attendance_today(homeroom, today) if today.weekday() < 5 else None,
        "lessons": lessons,
        "assignments": user.teaching_assignments.filter(section__academic_year=year).select_related("section__grade_level", "subject"),
    }


def bursar_context(request, ctx):
    from apps.fees.models import Payment
    from apps.fees.services import balances, term_collection

    owing = [r for r in balances() if r["balance"] > 0]
    return {
        "fees": term_collection(ctx["term"]) if ctx["term"] else None,
        "owing_count": len(owing),
        "owing_total": sum(r["balance"] for r in owing),
        "today_payments": Payment.objects.filter(paid_on=ctx["today"], voided=False).select_related("student"),
    }


def child_summary(student, term, today):
    from apps.fees.services import student_balance

    section = student.current_section()
    card = ReportCard.objects.filter(student=student, term=term, published=True).first() if term else None
    results = term_results(student, term, section) if (term and card and section) else []
    lessons = TimetableSlot.objects.filter(section=section, day=today.isoweekday()).select_related("subject", "period") if section else []
    return {
        "student": student, "section": section,
        "attendance": AttendanceRecord.summary(student, term) if term else None,
        "card": card, "results": results, "overall": overall_average(results),
        "balance": student_balance(student), "lessons": lessons,
    }


def parent_context(request, ctx):
    children = list(request.user.children.filter(status=Student.Status.ACTIVE))
    if not children:
        return {"children": [], "child": None}
    selected = request.GET.get("child")
    child = next((c for c in children if str(c.id) == selected), children[0])
    return {"children": children, "child": child, "summary": child_summary(child, ctx["term"], ctx["today"])}


def student_context(request, ctx):
    student = getattr(request.user, "student_profile", None)
    if student is None:
        return {"summary": None}
    summary = child_summary(student, ctx["term"], ctx["today"])
    summary.pop("balance")  # Fees are shown to parents and the bursar only.
    return {"summary": summary}


def home(request):
    return redirect("dashboard" if request.user.is_authenticated else "login")

