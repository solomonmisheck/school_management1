from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.school.models import Enrollment, Student

from .models import FeeStructure, Invoice, InvoiceLine, Payment


def total_invoiced(student):
    return InvoiceLine.objects.filter(invoice__student=student).aggregate(t=Sum("amount"))["t"] or Decimal(0)


def total_paid(student):
    return Payment.objects.filter(student=student, voided=False).aggregate(t=Sum("amount"))["t"] or Decimal(0)


def student_balance(student):
    """Positive means the family owes the school; negative means credit."""
    return total_invoiced(student) - total_paid(student)


def statement(student):
    """Invoices and payments in date order with a running balance."""
    entries = []
    for inv in Invoice.objects.filter(student=student).prefetch_related("lines").select_related("term"):
        entries.append({"date": inv.issued_on, "kind": "invoice", "ref": inv.number, "obj": inv,
                        "description": f"Fees for {inv.term}", "debit": inv.total, "credit": None})
    for p in Payment.objects.filter(student=student, voided=False):
        entries.append({"date": p.paid_on, "kind": "payment", "ref": p.receipt_no, "obj": p,
                        "description": f"Payment – {p.get_method_display()} {p.reference}".strip(), "debit": None, "credit": p.amount})
    entries.sort(key=lambda e: (e["date"], 0 if e["kind"] == "invoice" else 1))
    running = Decimal(0)
    for e in entries:
        running += (e["debit"] or 0) - (e["credit"] or 0)
        e["balance"] = running
    return entries


@transaction.atomic
def generate_invoices(term, user, due_date=None, grade_level=None):
    """Create one invoice per active student enrolled this year, from the term's fee structure.

    Students who already have an invoice for the term are skipped. Returns (created, skipped).
    """
    structures = FeeStructure.objects.filter(term=term)
    if grade_level:
        structures = structures.filter(grade_level=grade_level)
    by_grade = {}
    for s in structures:
        by_grade.setdefault(s.grade_level_id, []).append(s)

    enrollments = Enrollment.objects.filter(
        academic_year=term.academic_year, student__status=Student.Status.ACTIVE,
        section__grade_level_id__in=by_grade.keys(),
    ).select_related("student", "section")
    existing = set(Invoice.objects.filter(term=term).values_list("student_id", flat=True))
    created = skipped = 0
    for enrollment in enrollments:
        if enrollment.student_id in existing:
            skipped += 1
            continue
        invoice = Invoice.objects.create(student=enrollment.student, term=term, due_date=due_date, created_by=user)
        InvoiceLine.objects.bulk_create([
            InvoiceLine(invoice=invoice, description=s.name, amount=s.amount)
            for s in by_grade[enrollment.section.grade_level_id]
        ])
        created += 1
    return created, skipped


def balances(students=None):
    """Students with a non-zero balance, largest debt first."""
    students = students if students is not None else Student.objects.filter(status=Student.Status.ACTIVE)
    invoiced = dict(InvoiceLine.objects.filter(invoice__student__in=students).values_list("invoice__student").annotate(t=Sum("amount")))
    paid = dict(Payment.objects.filter(student__in=students, voided=False).values_list("student").annotate(t=Sum("amount")))
    rows = []
    for student in students:
        balance = invoiced.get(student.id, Decimal(0)) - paid.get(student.id, Decimal(0))
        if balance:
            rows.append({"student": student, "invoiced": invoiced.get(student.id, Decimal(0)), "paid": paid.get(student.id, Decimal(0)), "balance": balance})
    rows.sort(key=lambda r: r["balance"], reverse=True)
    return rows


def term_collection(term):
    """Totals for a term: amount invoiced, and payments received during the term's dates."""
    invoiced = InvoiceLine.objects.filter(invoice__term=term).aggregate(t=Sum("amount"))["t"] or Decimal(0)
    collected = Payment.objects.filter(voided=False, paid_on__range=(term.start_date, term.end_date)).aggregate(t=Sum("amount"))["t"] or Decimal(0)
    rate = round(collected / invoiced * 100) if invoiced else None
    return {"invoiced": invoiced, "collected": collected, "rate": rate}
