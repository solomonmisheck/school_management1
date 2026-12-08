from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.models import TEACHING_ROLES, Role
from apps.accounts.permissions import role_required, sections_for, teaching_sections_for
from apps.school.models import AcademicYear, ClassSection

from .forms import SlotForm
from .models import Day, Period, TimetableSlot


def build_grid(slots):
    """Rows of periods, columns of days. Each cell holds the slot or None."""
    by_key = {(s.day, s.period_id): s for s in slots}
    periods = Period.objects.all()
    return [{"period": p, "cells": [{"day": d, "slot": by_key.get((d, p.id))} for d, _ in Day.choices]} for p in periods]


@login_required
def timetable_home(request):
    year = AcademicYear.current()
    user = request.user
    if user.role in TEACHING_ROLES and not request.GET.get("section") and teaching_sections_for(user).exists():
        slots = TimetableSlot.objects.filter(teacher=user, section__academic_year=year).select_related("section__grade_level", "subject", "period")
        return render(request, "timetable/grid.html", {"grid": build_grid(slots), "days": Day.choices, "title": "My teaching timetable", "teacher_view": True})

    sections = sections_for(user).filter(academic_year=year) if user.role != Role.BURSAR else ClassSection.objects.none()
    section_id = request.GET.get("section")
    section = sections.filter(pk=section_id).first() if section_id else sections.first()
    slots = TimetableSlot.objects.filter(section=section).select_related("subject", "teacher", "period") if section else []
    return render(request, "timetable/grid.html", {
        "grid": build_grid(slots), "days": Day.choices, "section": section, "sections": sections,
        "title": f"Timetable · {section}" if section else "Timetable", "can_edit": user.role == Role.ADMIN,
    })


@role_required(Role.ADMIN)
def slot_edit(request, section_id, day, period_id):
    if day not in Day.values:
        raise Http404("No such school day")
    section = get_object_or_404(ClassSection, pk=section_id)
    period = get_object_or_404(Period, pk=period_id)
    instance = TimetableSlot.objects.filter(section=section, day=day, period=period).first()
    if request.method == "POST" and "delete" in request.POST and instance:
        instance.delete()
        messages.success(request, "Lesson removed.")
        return redirect(f"{reverse('timetable')}?section={section.id}")
    form = SlotForm(request.POST or None, instance=instance, section=section, day=day, period=period)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Lesson saved.")
        return redirect(f"{reverse('timetable')}?section={section.id}")
    return render(request, "timetable/slot_form.html", {
        "form": form, "section": section, "period": period, "day": Day(day).label, "instance": instance,
    })
