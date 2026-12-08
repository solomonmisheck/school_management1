import pytest
from django.urls import reverse

from apps.timetable.models import Period, TimetableSlot

pytestmark = pytest.mark.django_db


def lesson():
    return Period.objects.filter(label="").first()


def test_teacher_double_booking_is_blocked(school, login):
    period = lesson()
    TimetableSlot.objects.create(section=school["section"], day=1, period=period, subject=school["maths"], teacher=school["teacher"])
    client = login(school["admin"])
    response = client.post(reverse("slot_edit", args=[school["other_section"].pk, 1, period.pk]), {
        "subject": school["maths"].pk, "teacher": school["teacher"].pk, "room": "",
    })
    assert response.status_code == 200
    assert b"already teaches" in response.content
    assert TimetableSlot.objects.count() == 1


def test_room_clash_is_blocked(school, login):
    period = lesson()
    TimetableSlot.objects.create(section=school["section"], day=2, period=period, subject=school["maths"], teacher=school["teacher"], room="Lab")
    client = login(school["admin"])
    response = client.post(reverse("slot_edit", args=[school["other_section"].pk, 2, period.pk]), {
        "subject": school["maths"].pk, "teacher": school["other_teacher"].pk, "room": "lab",
    })
    assert b"already used" in response.content


def test_no_lessons_in_breaks(school, login):
    brk = Period.objects.exclude(label="").first()
    client = login(school["admin"])
    response = client.post(reverse("slot_edit", args=[school["section"].pk, 1, brk.pk]), {
        "subject": school["maths"].pk, "teacher": school["teacher"].pk,
    })
    assert b"break" in response.content
    assert not TimetableSlot.objects.exists()


def test_parent_sees_child_timetable(school, login):
    response = login(school["parent"]).get(reverse("timetable"))
    assert response.status_code == 200
    assert b"Grade 5 East" in response.content
