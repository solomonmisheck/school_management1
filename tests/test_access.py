"""Role-based access: each role reaches its own pages and nothing else."""
import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db

ROLES = ["admin", "deputy", "teacher", "bursar", "parent", "student"]


@pytest.mark.parametrize("role", ROLES)
def test_every_role_has_a_dashboard(school, login, role):
    response = login(school[role]).get(reverse("dashboard"))
    assert response.status_code == 200


def test_anonymous_user_is_sent_to_login(client):
    response = client.get(reverse("dashboard"))
    assert response.status_code == 302
    assert reverse("login") in response.url


FEE_VIEW_PAGES = ["fees_home", "fee_structure", "invoice_list", "payment_list", "balance_list"]


@pytest.mark.parametrize("role,can_view,can_edit", [
    ("admin", True, True), ("bursar", True, True),
    ("deputy", True, False), ("teacher", True, False),
    ("parent", False, False), ("student", False, False),
])
def test_fee_access_by_role(school, login, role, can_view, can_edit):
    client = login(school[role])
    for name in FEE_VIEW_PAGES:
        status = client.get(reverse(name)).status_code
        assert (status == 200) == can_view, f"{role} viewing {name} returned {status}"
    status = client.get(reverse("payment_create")).status_code
    assert (status == 200) == can_edit, f"{role} on payment_create returned {status}"


def test_view_only_roles_cannot_post_fee_changes(school, login):
    for role in ["deputy", "teacher"]:
        client = login(school[role])
        response = client.post(reverse("fee_structure_add"), {"term": school["term"].pk, "grade_level": school["grade5"].pk, "name": "Tuition", "amount": "100"})
        assert response.status_code == 403
    from apps.fees.models import FeeStructure
    assert not FeeStructure.objects.exists()


def test_admin_can_record_payment(school, login):
    client = login(school["admin"])
    response = client.post(reverse("payment_create"), {"student": school["amani"].pk, "amount": "500", "paid_on": "2026-09-10", "method": "cash", "reference": ""})
    assert response.status_code == 302


def test_teacher_sees_fees_only_for_own_learners(school, login):
    client = login(school["teacher"])
    assert client.get(reverse("statement", args=[school["amani"].pk])).status_code == 200
    assert client.get(reverse("statement", args=[school["other"].pk])).status_code == 403


def test_deputy_sees_every_learners_fees_and_classes(school, login):
    client = login(school["deputy"])
    assert client.get(reverse("statement", args=[school["other"].pk])).status_code == 200
    assert client.get(reverse("section_detail", args=[school["other_section"].pk])).status_code == 200
    assert client.get(reverse("section_reports", args=[school["section"].pk])).status_code == 200


def test_deputy_cannot_take_attendance_for_class_they_dont_run(school, login):
    client = login(school["deputy"])
    assert client.get(reverse("take_attendance", args=[school["section"].pk])).status_code == 403


def test_deputy_cannot_manage_users_or_setup(school, login):
    client = login(school["deputy"])
    assert client.get(reverse("user_list")).status_code == 403
    assert client.get("/setup/").status_code == 302  # sent to the setup panel's login


def test_parent_sees_only_own_child(school, login):
    client = login(school["parent"])
    assert client.get(reverse("student_detail", args=[school["amani"].pk])).status_code == 200
    assert client.get(reverse("student_detail", args=[school["other"].pk])).status_code == 403


def test_parent_statement_only_for_own_child(school, login):
    client = login(school["parent"])
    assert client.get(reverse("statement", args=[school["amani"].pk])).status_code == 200
    assert client.get(reverse("statement", args=[school["other"].pk])).status_code == 403


def test_teacher_sees_only_own_classes(school, login):
    client = login(school["teacher"])
    assert client.get(reverse("section_detail", args=[school["section"].pk])).status_code == 200
    assert client.get(reverse("section_detail", args=[school["other_section"].pk])).status_code == 404
    response = client.get(reverse("student_list"))
    assert b"Amani" in response.content and b"Chebet" not in response.content


def test_teacher_cannot_take_attendance_for_another_class(school, login):
    client = login(school["teacher"])
    assert client.get(reverse("take_attendance", args=[school["other_section"].pk])).status_code == 404


def test_teacher_cannot_open_gradebook_for_subject_they_dont_teach(school, login):
    client = login(school["other_teacher"])
    url = reverse("gradebook", args=[school["section"].pk, school["maths"].pk])
    assert client.get(url).status_code == 403


def test_only_admin_manages_users(school, login):
    assert login(school["admin"]).get(reverse("user_list")).status_code == 200
    assert login(school["teacher"]).get(reverse("user_list")).status_code == 403


def test_student_cannot_see_fee_balance_on_dashboard(school, login):
    response = login(school["student"]).get(reverse("dashboard"))
    assert b"Fee balance" not in response.content


def test_teacher_can_only_post_to_own_class(school, login):
    client = login(school["teacher"])
    response = client.post(reverse("announcement_create"), {
        "title": "Hi", "body": "Hello", "audience": "section", "section": school["other_section"].pk,
    })
    assert response.status_code == 200  # form re-shown with an error
    from apps.announcements.models import Announcement
    assert not Announcement.objects.exists()
