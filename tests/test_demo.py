"""The demo seed runs end to end and every main page renders for its role."""
import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

PAGES = {
    "admin@demo.school": ["dashboard", "student_list", "section_list", "attendance_home", "gradebook_home", "timetable", "announcement_list", "user_list", "fees_home", "payment_create"],
    "deputy@demo.school": ["dashboard", "student_list", "section_list", "attendance_home", "gradebook_home", "timetable", "fees_home", "payment_list", "balance_list"],
    "achieng@demo.school": ["dashboard", "student_list", "section_list", "attendance_home", "gradebook_home", "timetable", "fees_home", "balance_list"],
    "bursar@demo.school": ["dashboard", "fees_home", "fee_structure", "invoice_list", "payment_list", "payment_create", "balance_list"],
    "parent@demo.school": ["dashboard", "timetable", "announcement_list"],
    "student@demo.school": ["dashboard", "timetable"],
}


def test_demo_data_pages_render(client):
    call_command("seed_demo", verbosity=0)
    for email, names in PAGES.items():
        client.force_login(User.objects.get(email=email))
        for name in names:
            response = client.get(reverse(name))
            assert response.status_code == 200, f"{email} {name} -> {response.status_code}"
