from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import SCHOOL_WIDE, TEACHING_ROLES, Role
from apps.accounts.permissions import STAFF, can_view_student, is_class_teacher, role_required, sections_for, teaches_subject
from apps.attendance.models import AttendanceRecord
from apps.school.models import AcademicYear, ClassSection, Student, Subject, TeachingAssignment, Term

from .forms import AssessmentForm, ReportCardCommentForm
from .models import Assessment, ReportCard, Score
from .services import overall_average, term_results


def selected_term(request):
    term_id = request.GET.get("term") or request.POST.get("term")
    if term_id:
        return get_object_or_404(Term, pk=term_id)
    return Term.current()


@role_required(*STAFF)
def gradebook_home(request):
    year = AcademicYear.current()
    assignments = TeachingAssignment.objects.filter(section__academic_year=year).select_related("section__grade_level", "subject", "teacher")
    if request.user.role in TEACHING_ROLES:
        assignments = assignments.filter(teacher=request.user)
    sections = sections_for(request.user).filter(academic_year=year)
    if request.user.role == Role.TEACHER:
        sections = sections.filter(class_teacher=request.user)
    return render(request, "grades/home.html", {"assignments": assignments, "report_sections": sections})


@role_required(*STAFF)
def gradebook(request, section_id, subject_id):
    section = get_object_or_404(ClassSection.objects.select_related("grade_level"), pk=section_id)
    subject = get_object_or_404(Subject, pk=subject_id)
    if not teaches_subject(request.user, section, subject):
        raise PermissionDenied
    term = selected_term(request)
    assessments = list(Assessment.objects.filter(section=section, subject=subject, term=term))
    students = list(section.active_students())
    scores = {(s.assessment_id, s.student_id): s for s in Score.objects.filter(assessment__in=assessments)}

    if request.method == "POST":
        errors = []
        with transaction.atomic():
            for a in assessments:
                for st in students:
                    raw = request.POST.get(f"score_{a.id}_{st.id}", "").strip()
                    key = (a.id, st.id)
                    if raw == "":
                        if key in scores:
                            scores[key].delete()
                        continue
                    try:
                        value = Decimal(raw)
                    except InvalidOperation:
                        errors.append(f"{st.full_name}, {a.name}: “{raw}” is not a number.")
                        continue
                    if value < 0 or value > a.max_score:
                        errors.append(f"{st.full_name}, {a.name}: must be between 0 and {a.max_score}.")
                        continue
                    Score.objects.update_or_create(assessment=a, student=st, defaults={"score": value, "entered_by": request.user})
        if errors:
            for e in errors[:10]:
                messages.error(request, e)
            messages.warning(request, "Other scores were saved. Fix the ones listed and save again.")
        else:
            messages.success(request, "Scores saved.")
        return redirect(f"{request.path}?term={term.id}")

    rows = []
    for st in students:
        cells = [{"assessment": a, "score": scores.get((a.id, st.id))} for a in assessments]
        results = [r for r in term_results(st, term, section) if r["subject"] == subject]
        rows.append({"student": st, "cells": cells, "result": results[0] if results else None})
    return render(request, "grades/gradebook.html", {
        "section": section, "subject": subject, "term": term, "assessments": assessments, "rows": rows,
        "terms": Term.objects.filter(academic_year=section.academic_year),
    })


@role_required(*STAFF)
def assessment_form(request, section_id, subject_id, pk=None):
    section = get_object_or_404(ClassSection, pk=section_id)
    subject = get_object_or_404(Subject, pk=subject_id)
    if not teaches_subject(request.user, section, subject):
        raise PermissionDenied
    term = selected_term(request)
    instance = get_object_or_404(Assessment, pk=pk, section=section, subject=subject) if pk else None
    form = AssessmentForm(request.POST or None, instance=instance, initial={"date": timezone.localdate()})
    if form.is_valid():
        a = form.save(commit=False)
        a.section, a.subject = section, subject
        if not instance:
            a.term, a.created_by = term, request.user
        a.save()
        messages.success(request, f"Saved assessment “{a.name}”.")
        return redirect(f"{reverse('gradebook', args=[section.id, subject.id])}?term={a.term_id}")
    return render(request, "grades/assessment_form.html", {"form": form, "section": section, "subject": subject, "term": term, "instance": instance})


@role_required(*STAFF)
def section_reports(request, section_id):
    """Class teacher's view of every student's term report, with publish controls for admins."""
    section = get_object_or_404(ClassSection.objects.select_related("grade_level"), pk=section_id)
    if not (is_class_teacher(request.user, section) or request.user.role in SCHOOL_WIDE):
        raise PermissionDenied
    term = selected_term(request)
    students = list(section.active_students())

    if request.method == "POST" and request.user.role == Role.ADMIN:
        publish = request.POST.get("action") == "publish"
        for st in students:
            card, _ = ReportCard.objects.get_or_create(student=st, term=term)
            card.published = publish
            card.published_at = timezone.now() if publish else None
            card.save()
        messages.success(request, f"Report cards {'published' if publish else 'unpublished'} for {section}.")
        return redirect(f"{request.path}?term={term.id}")

    cards = {c.student_id: c for c in ReportCard.objects.filter(term=term, student__in=students)}
    rows = []
    for st in students:
        results = term_results(st, term, section)
        rows.append({"student": st, "average": overall_average(results), "card": cards.get(st.id)})
    ranked = sorted([r for r in rows if r["average"] is not None], key=lambda r: r["average"], reverse=True)
    for position, r in enumerate(ranked, start=1):
        r["position"] = position
    return render(request, "grades/section_reports.html", {
        "section": section, "term": term, "rows": rows,
        "terms": Term.objects.filter(academic_year=section.academic_year),
    })


def report_context(request, student, term):
    if not can_view_student(request.user, student):
        raise PermissionDenied
    card, _ = ReportCard.objects.get_or_create(student=student, term=term)
    if request.user.role in (Role.PARENT, Role.STUDENT) and not card.published:
        raise PermissionDenied("This report card has not been published yet.")
    enrollment = student.enrollments.filter(academic_year=term.academic_year).select_related("section__grade_level", "section__class_teacher").first()
    results = term_results(student, term, enrollment.section if enrollment else None)
    return {
        "student": student, "term": term, "card": card, "enrollment": enrollment, "results": results,
        "overall": overall_average(results), "attendance": AttendanceRecord.summary(student, term),
    }


@login_required
def report_card(request, student_id, term_id):
    student = get_object_or_404(Student, pk=student_id)
    term = get_object_or_404(Term, pk=term_id)
    context = report_context(request, student, term)
    enrollment = context["enrollment"]
    can_comment = enrollment is not None and request.user.role in STAFF and is_class_teacher(request.user, enrollment.section)
    form = ReportCardCommentForm(request.POST or None, instance=context["card"]) if can_comment else None
    if form is not None and request.user.role != Role.ADMIN:
        form.fields["head_teacher_comment"].disabled = True
    if form is not None and request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Comments saved.")
        return redirect("report_card", student_id=student.id, term_id=term.id)
    context["form"] = form
    return render(request, "grades/report_card.html", context)


@login_required
def report_card_pdf(request, student_id, term_id):
    student = get_object_or_404(Student, pk=student_id)
    term = get_object_or_404(Term, pk=term_id)
    context = report_context(request, student, term)
    context["printing"] = True
    html = render_to_string("grades/report_card_print.html", context, request=request)
    filename = f"report-{student.admission_no}-term{term.number}-{term.academic_year.name}"
    try:
        from weasyprint import HTML
    except (ImportError, OSError):
        # WeasyPrint's system libraries are missing: serve the print-ready page instead.
        return HttpResponse(html)
    pdf = HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
    return response
