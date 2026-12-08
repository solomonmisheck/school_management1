from decimal import Decimal

import pytest
from django.urls import reverse

from apps.fees.models import FeeStructure, Invoice, Payment
from apps.fees.services import generate_invoices, statement, student_balance

pytestmark = pytest.mark.django_db


@pytest.fixture
def fees(school):
    term = school["term"]
    FeeStructure.objects.create(term=term, grade_level=school["grade5"], name="Tuition", amount=12000)
    FeeStructure.objects.create(term=term, grade_level=school["grade5"], name="Lunch", amount=6500)
    return school


def test_generate_invoices_once_per_learner(fees):
    term = fees["term"]
    created, skipped = generate_invoices(term, fees["bursar"])
    assert (created, skipped) == (3, 0)
    assert generate_invoices(term, fees["bursar"]) == (0, 3)
    invoice = Invoice.objects.get(student=fees["amani"], term=term)
    assert invoice.total == Decimal(18500)
    assert invoice.number.startswith("INV-2026-")


def test_balance_and_statement(fees):
    generate_invoices(fees["term"], fees["bursar"])
    amani = fees["amani"]
    Payment.objects.create(student=amani, amount=10000, method="mpesa", reference="QWE123", received_by=fees["bursar"])
    assert student_balance(amani) == Decimal(8500)
    entries = statement(amani)
    assert entries[-1]["balance"] == Decimal(8500)


def test_bursar_records_payment_with_mpesa_code(fees, login):
    client = login(fees["bursar"])
    response = client.post(reverse("payment_create"), {
        "student": fees["amani"].pk, "amount": "5000", "paid_on": "2026-09-10", "method": "mpesa", "reference": "sdk12ab",
    })
    payment = Payment.objects.get()
    assert response.status_code == 302 and response.url == reverse("receipt", args=[payment.pk])
    assert payment.reference == "SDK12AB"
    assert payment.receipt_no.startswith("RCT-")


def test_duplicate_mpesa_code_rejected(fees, login):
    client = login(fees["bursar"])
    data = {"student": fees["amani"].pk, "amount": "5000", "paid_on": "2026-09-10", "method": "mpesa", "reference": "ABC999"}
    client.post(reverse("payment_create"), data)
    response = client.post(reverse("payment_create"), data)
    assert response.status_code == 200
    assert Payment.objects.count() == 1


def test_mpesa_payment_needs_reference(fees, login):
    client = login(fees["bursar"])
    response = client.post(reverse("payment_create"), {"student": fees["amani"].pk, "amount": "100", "paid_on": "2026-09-10", "method": "mpesa", "reference": ""})
    assert response.status_code == 200
    assert not Payment.objects.exists()


def test_voided_payment_no_longer_counts(fees, login):
    generate_invoices(fees["term"], fees["bursar"])
    amani = fees["amani"]
    p = Payment.objects.create(student=amani, amount=18500, method="cash", received_by=fees["bursar"])
    assert student_balance(amani) == 0
    login(fees["bursar"]).post(reverse("payment_void", args=[p.pk]), {"reason": "Entered twice"})
    p.refresh_from_db()
    assert p.voided and student_balance(amani) == Decimal(18500)


def test_bursary_line_reduces_invoice(fees, login):
    generate_invoices(fees["term"], fees["bursar"])
    invoice = Invoice.objects.get(student=fees["amani"])
    login(fees["bursar"]).post(reverse("invoice_detail", args=[invoice.pk]), {"description": "Bursary", "amount": "-5000"})
    assert invoice.total == Decimal(13500)
