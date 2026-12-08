from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import Role
from apps.accounts.permissions import STAFF, can_view_student, role_required, sections_for, students_for

from .forms import StudentForm
from .models import AcademicYear, Student


@role_required(*STAFF)
def student_list(request):
    year = AcademicYear.current()
    students = students_for(request.user).prefetch_related("enrollments__section__grade_level")
    sections = sections_for(request.user).filter(academic_year=year)
    q = request.GET.get("q", "").strip()
    section_id = request.GET.get("section")
    status = request.GET.get("status", Student.Status.ACTIVE)
    if q:
        students = students.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(admission_no__icontains=q) | Q(upi__icontains=q))
    if section_id:
        students = students.filter(enrollments__section_id=section_id)
    if status:
        students = students.filter(status=status)
    page = Paginator(students.distinct(), 50).get_page(request.GET.get("page"))
    return render(request, "school/student_list.html", {
        "page": page, "sections": sections, "q": q, "section_id": section_id,
        "status": status, "statuses": Student.Status.choices,
    })


@login_required
def student_detail(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if not can_view_student(request.user, student):
        raise PermissionDenied
    from apps.attendance.models import AttendanceRecord
    from apps.grades.services import term_results
    from apps.school.models import Term

    term = Term.current()
    attendance = AttendanceRecord.summary(student, term) if term else None
    results = term_results(student, term) if term else []
    if request.user.role in (Role.PARENT, Role.STUDENT):
        from apps.grades.models import ReportCard

        if not ReportCard.objects.filter(student=student, term=term, published=True).exists():
            results = []  # Families see grades once the report card is published.
    context = {"student": student, "term": term, "attendance": attendance, "results": results,
               "enrollment": student.current_enrollment()}
    if request.user.can_view_fees or request.user.role == Role.PARENT:
        from apps.fees.services import student_balance
        context["balance"] = student_balance(student)
    return render(request, "school/student_detail.html", context)


@role_required(Role.ADMIN)
def student_create(request):
    form = StudentForm(request.POST or None)
    if form.is_valid():
        student = form.save()
        messages.success(request, f"Added {student}.")
        return redirect("student_detail", pk=student.pk)
    return render(request, "school/student_form.html", {"form": form, "title": "Add student"})


@role_required(Role.ADMIN)
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = StudentForm(request.POST or None, instance=student)
    if form.is_valid():
        form.save()
        messages.success(request, f"Saved {student}.")
        return redirect("student_detail", pk=student.pk)
    return render(request, "school/student_form.html", {"form": form, "title": f"Edit {student}"})


@role_required(*STAFF)
def section_list(request):
    year = AcademicYear.current()
    sections = sections_for(request.user).filter(academic_year=year).select_related("class_teacher")
    return render(request, "school/section_list.html", {"sections": sections, "year": year})


@role_required(*STAFF)
def section_detail(request, pk):
    section = get_object_or_404(sections_for(request.user), pk=pk)
    return render(request, "school/section_detail.html", {
        "section": section,
        "students": section.active_students(),
        "assignments": section.teaching_assignments.select_related("subject", "teacher"),
    })

