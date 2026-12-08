import pytest
from django.core import mail
from django.urls import reverse

from apps.attendance.models import AttendanceRecord

pytestmark = pytest.mark.django_db


def test_class_teacher_takes_attendance_and_parents_are_emailed(school, login, school_day, django_capture_on_commit_callbacks):
    client = login(school["teacher"])
    amani, brian = school["amani"], school["brian"]
    url = reverse("take_attendance", args=[school["section"].pk])
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(url, {"date": school_day.isoformat(), f"status_{amani.id}": "A", f"status_{brian.id}": "P"})
    assert response.status_code == 302
    assert AttendanceRecord.objects.get(student=amani, date=school_day).status == "A"
    assert AttendanceRecord.objects.get(student=brian, date=school_day).status == "P"
    assert len(mail.outbox) == 1
    assert "parent@t.test" in mail.outbox[0].to


def test_resubmitting_does_not_email_twice(school, login, school_day, django_capture_on_commit_callbacks):
    client = login(school["teacher"])
    amani = school["amani"]
    url = reverse("take_attendance", args=[school["section"].pk])
    data = {"date": school_day.isoformat(), f"status_{amani.id}": "A"}
    with django_capture_on_commit_callbacks(execute=True):
        client.post(url, data)
    with django_capture_on_commit_callbacks(execute=True):
        client.post(url, data)
    assert len(mail.outbox) == 1
    assert AttendanceRecord.objects.filter(student=amani).count() == 1


def test_summary_counts_late_as_attended(school, school_day):
    term = school["term"]
    amani = school["amani"]
    AttendanceRecord.objects.create(student=amani, section=school["section"], date=school_day, status="L")
    AttendanceRecord.objects.create(student=amani, section=school["section"], date=school_day.replace(day=16), status="A")
    summary = AttendanceRecord.summary(amani, term)
    assert summary["late"] == 1 and summary["absent"] == 1
    assert summary["rate"] == 50.0


def test_future_dates_are_rejected(school, login):
    client = login(school["teacher"])
    url = reverse("take_attendance", args=[school["section"].pk]) + "?date=2099-01-05"
    response = client.get(url)
    assert response.status_code == 302
