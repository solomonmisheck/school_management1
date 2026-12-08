import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import Role
from apps.accounts.permissions import STAFF, is_class_teacher, role_required, sections_for
from apps.school.models import AcademicYear

from .models import AttendanceRecord
from .tasks import notify_absences


def parse_date(value):
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        return timezone.localdate()


@role_required(*STAFF)
def attendance_home(request):
    """Pick a class and date. Teachers see the classes they are class teacher for."""
    year = AcademicYear.current()
    sections = sections_for(request.user).filter(academic_year=year)
    if request.user.role == Role.TEACHER:
        sections = sections.filter(class_teacher=request.user)
    day = parse_date(request.GET.get("date"))
    marked = set(AttendanceRecord.objects.filter(date=day, section__in=sections).values_list("section_id", flat=True))
    rows = [{"section": s, "marked": s.id in marked, "can_take": is_class_teacher(request.user, s)} for s in sections]
    return render(request, "attendance/home.html", {"rows": rows, "day": day})


@role_required(*STAFF)
def take_attendance(request, section_id):
    section = get_object_or_404(sections_for(request.user), pk=section_id)
    if not is_class_teacher(request.user, section):
        raise PermissionDenied("Only the class teacher or an admin can take attendance for this class.")
    day = parse_date(request.GET.get("date") or request.POST.get("date"))
    if day > timezone.localdate():
        messages.error(request, "You can't take attendance for a future date.")
        return redirect("attendance_home")

    students = list(section.active_students())
    existing = {r.student_id: r for r in AttendanceRecord.objects.filter(section=section, date=day)}

    if request.method == "POST":
        new_absences = []
        with transaction.atomic():
            for student in students:
                status = request.POST.get(f"status_{student.id}", AttendanceRecord.Status.PRESENT)
                if status not in AttendanceRecord.Status.values:
                    status = AttendanceRecord.Status.PRESENT
                note = request.POST.get(f"note_{student.id}", "").strip()[:200]
                previous = existing.get(student.id)
                record, _ = AttendanceRecord.objects.update_or_create(
                    student=student, date=day,
                    defaults={"section": section, "status": status, "note": note, "marked_by": request.user},
                )
                if status == AttendanceRecord.Status.ABSENT and (previous is None or previous.status != status):
                    new_absences.append(record.id)
        if new_absences:
            transaction.on_commit(lambda: notify_absences.delay(new_absences))
        messages.success(request, f"Attendance saved for {section} on {day:%d %b %Y}.")
        return redirect("attendance_home")

    rows = [{
        "student": s,
        "status": existing[s.id].status if s.id in existing else AttendanceRecord.Status.PRESENT,
        "note": existing[s.id].note if s.id in existing else "",
    } for s in students]
    return render(request, "attendance/take.html", {
        "section": section, "day": day, "rows": rows, "statuses": AttendanceRecord.Status.choices,
        "already_marked": bool(existing),
    })


@role_required(*STAFF)
def section_report(request, section_id):
    """Monthly register: one row per student, one column per school day with records."""
    section = get_object_or_404(sections_for(request.user), pk=section_id)
    today = timezone.localdate()
    try:
        month = datetime.date.fromisoformat(request.GET.get("month", "") + "-01")
    except ValueError:
        month = today.replace(day=1)
    next_month = (month + datetime.timedelta(days=32)).replace(day=1)
    records = AttendanceRecord.objects.filter(section=section, date__gte=month, date__lt=next_month)
    days = sorted({r.date for r in records})
    by_key = {(r.student_id, r.date): r.status for r in records}
    rows = []
    for student in section.active_students():
        marks = [by_key.get((student.id, d), "") for d in days]
        attended = sum(1 for m in marks if m in ("P", "L"))
        counted = sum(1 for m in marks if m)
        rows.append({"student": student, "marks": marks, "rate": round(attended / counted * 100) if counted else None})
    return render(request, "attendance/report.html", {
        "section": section, "month": month, "days": days, "rows": rows,
        "prev": (month - datetime.timedelta(days=1)).strftime("%Y-%m"), "next": next_month.strftime("%Y-%m"),
    })
