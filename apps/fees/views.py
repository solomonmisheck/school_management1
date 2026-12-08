"""Fee pages.

Admin and bursar: view and edit everything.
Deputy head teacher: view everything, no edits.
Teacher: view the fee structure, and fees for learners in their own classes, no edits.
Parent: their own children's statements and receipts.
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.models import Role
from apps.accounts.permissions import can_view_student_fees, fee_editor_required, fee_viewer_required, students_for
from apps.school.models import Student, Term

from .forms import CopyStructureForm, FeeStructureForm, GenerateInvoicesForm, InvoiceLineForm, PaymentForm, VoidPaymentForm
from .models import FeeStructure, Invoice, InvoiceLine, Payment
from .services import balances, generate_invoices, statement, student_balance, term_collection


def selected_term(request):
    term_id = request.GET.get("term") or request.POST.get("term")
    return get_object_or_404(Term, pk=term_id) if term_id else Term.current()


def school_wide(user):
    """Teachers see only their own learners' fees; everyone else with fee access sees the whole school."""
    return user.role != Role.TEACHER


def visible_students(user):
    return students_for(user).filter(status=Student.Status.ACTIVE)


@fee_viewer_required
def fees_home(request):
    term = selected_term(request)
    payments = Payment.objects.select_related("student").filter(voided=False)
    if not school_wide(request.user):
        payments = payments.filter(student__in=visible_students(request.user))
    return render(request, "fees/home.html", {
        "term": term, "terms": Term.objects.all(),
        "totals": term_collection(term) if term and school_wide(request.user) else None,
        "recent": payments[:10],
        "top_balances": [r for r in balances(visible_students(request.user)) if r["balance"] > 0][:10],
    })


# Fee structure -----------------------------------------------------------

@fee_viewer_required
def structure(request):
    term = selected_term(request)
    lines = FeeStructure.objects.filter(term=term).select_related("grade_level")
    grades = {}
    for line in lines:
        grades.setdefault(line.grade_level, []).append(line)
    groups = [{"grade": g, "lines": ls, "total": sum(l.amount for l in ls)} for g, ls in grades.items()]
    return render(request, "fees/structure.html", {
        "term": term, "terms": Term.objects.all(), "groups": groups,
        "form": FeeStructureForm(), "copy_form": CopyStructureForm(),
    })


@fee_editor_required
def structure_add(request):
    term = selected_term(request)
    form = FeeStructureForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        line = form.save(commit=False)
        line.term = term
        if FeeStructure.objects.filter(term=term, grade_level=line.grade_level, name=line.name).exists():
            messages.error(request, f"{line.grade_level} already has a “{line.name}” line this term.")
        else:
            line.save()
            messages.success(request, f"Added {line.name} for {line.grade_level}.")
    elif request.method == "POST":
        messages.error(request, "Check the fee line: every field is required.")
    return redirect(f"{reverse('fee_structure')}?term={term.id}")


@fee_editor_required
def structure_edit(request, pk):
    line = get_object_or_404(FeeStructure, pk=pk)
    form = FeeStructureForm(request.POST or None, instance=line)
    if request.method == "POST" and "delete" in request.POST:
        line.delete()
        messages.success(request, "Fee line removed. Invoices already issued are not changed.")
        return redirect(f"{reverse('fee_structure')}?term={line.term_id}")
    if form.is_valid():
        form.save()
        messages.success(request, "Fee line saved. Invoices already issued are not changed.")
        return redirect(f"{reverse('fee_structure')}?term={line.term_id}")
    return render(request, "fees/structure_edit.html", {"form": form, "line": line})


@fee_editor_required
def structure_copy(request):
    term = selected_term(request)
    form = CopyStructureForm(request.POST)
    if form.is_valid():
        copied = 0
        for src in FeeStructure.objects.filter(term=form.cleaned_data["source_term"]):
            _, made = FeeStructure.objects.get_or_create(term=term, grade_level=src.grade_level, name=src.name, defaults={"amount": src.amount})
            copied += made
        messages.success(request, f"Copied {copied} fee lines into {term}.")
    return redirect(f"{reverse('fee_structure')}?term={term.id}")


# Invoices ----------------------------------------------------------------

@fee_viewer_required
def invoice_list(request):
    term = selected_term(request)
    invoices = Invoice.objects.filter(term=term).select_related("student").annotate(amount=Sum("lines__amount")).order_by("number")
    if not school_wide(request.user):
        invoices = invoices.filter(student__in=visible_students(request.user))
    q = request.GET.get("q", "").strip()
    if q:
        invoices = invoices.filter(Q(student__first_name__icontains=q) | Q(student__last_name__icontains=q) | Q(student__admission_no__icontains=q) | Q(number__icontains=q))
    page = Paginator(invoices, 50).get_page(request.GET.get("page"))
    return render(request, "fees/invoice_list.html", {
        "term": term, "terms": Term.objects.all(), "page": page, "q": q, "generate_form": GenerateInvoicesForm(),
    })


@fee_editor_required
def invoice_generate(request):
    term = selected_term(request)
    form = GenerateInvoicesForm(request.POST)
    if form.is_valid():
        created, skipped = generate_invoices(term, request.user, form.cleaned_data["due_date"], form.cleaned_data["grade_level"])
        if created == 0 and skipped == 0:
            messages.warning(request, "No invoices made. Check the fee structure for this term and that students are enrolled.")
        else:
            messages.success(request, f"Created {created} invoices. Skipped {skipped} students who already had one.")
    return redirect(f"{reverse('invoice_list')}?term={term.id}")


@fee_viewer_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(Invoice.objects.select_related("student", "term"), pk=pk)
    if not can_view_student_fees(request.user, invoice.student):
        raise PermissionDenied
    form = InvoiceLineForm(request.POST or None)
    if request.method == "POST":
        if not request.user.can_edit_fees:
            raise PermissionDenied
        if "remove_line" in request.POST:
            InvoiceLine.objects.filter(invoice=invoice, pk=request.POST["remove_line"]).delete()
            messages.success(request, "Line removed.")
            return redirect("invoice_detail", pk=invoice.pk)
        if form.is_valid():
            line = form.save(commit=False)
            line.invoice = invoice
            line.save()
            messages.success(request, "Line added.")
            return redirect("invoice_detail", pk=invoice.pk)
    return render(request, "fees/invoice_detail.html", {
        "invoice": invoice, "form": form, "balance": student_balance(invoice.student),
    })


# Payments ----------------------------------------------------------------

@fee_viewer_required
def payment_list(request):
    payments = Payment.objects.select_related("student", "received_by")
    if not school_wide(request.user):
        payments = payments.filter(student__in=visible_students(request.user))
    q = request.GET.get("q", "").strip()
    if q:
        payments = payments.filter(Q(student__first_name__icontains=q) | Q(student__last_name__icontains=q) | Q(student__admission_no__icontains=q) | Q(reference__icontains=q) | Q(receipt_no__icontains=q))
    page = Paginator(payments, 50).get_page(request.GET.get("page"))
    return render(request, "fees/payment_list.html", {"page": page, "q": q})


@fee_editor_required
def payment_create(request):
    initial = {}
    if request.GET.get("student"):
        initial["student"] = request.GET["student"]
    form = PaymentForm(request.POST or None, initial=initial)
    if form.is_valid():
        with transaction.atomic():
            payment = form.save(commit=False)
            payment.received_by = request.user
            payment.save()
        messages.success(request, f"Payment recorded. Receipt {payment.receipt_no}.")
        return redirect("receipt", pk=payment.pk)
    return render(request, "fees/payment_form.html", {"form": form})


@fee_editor_required
def payment_void(request, pk):
    payment = get_object_or_404(Payment, pk=pk, voided=False)
    form = VoidPaymentForm(request.POST or None)
    if form.is_valid():
        payment.voided = True
        payment.void_reason = form.cleaned_data["reason"]
        payment.voided_by = request.user
        payment.save()
        messages.success(request, f"Receipt {payment.receipt_no} voided.")
        return redirect("statement", student_id=payment.student_id)
    return render(request, "fees/payment_void.html", {"form": form, "payment": payment})


@login_required
def receipt(request, pk):
    payment = get_object_or_404(Payment.objects.select_related("student", "received_by"), pk=pk)
    if not can_view_student_fees(request.user, payment.student):
        raise PermissionDenied
    return render(request, "fees/receipt.html", {"payment": payment, "balance": student_balance(payment.student)})


@login_required
def student_statement(request, student_id):
    student = get_object_or_404(Student, pk=student_id)
    if not can_view_student_fees(request.user, student):
        raise PermissionDenied
    return render(request, "fees/statement.html", {
        "student": student, "entries": statement(student), "balance": student_balance(student),
    })


# Balances and reminders --------------------------------------------------

@fee_viewer_required
def balance_list(request):
    rows = [r for r in balances(visible_students(request.user)) if r["balance"] > 0]
    if request.method == "POST":
        if not request.user.can_edit_fees:
            raise PermissionDenied
        sent = 0
        for r in rows:
            emails = [g.email for g in r["student"].guardians.all() if g.email]
            if not emails:
                continue
            send_mail(
                subject=f"Fee balance for {r['student'].full_name}",
                message=(
                    f"Dear parent,\n\nThe fee balance for {r['student'].full_name} (Adm. {r['student'].admission_no}) "
                    f"is {settings.CURRENCY} {r['balance']:,.2f}.\n\nPlease pay at your earliest convenience and keep "
                    f"the M-Pesa or bank reference. Contact the bursar's office with any questions.\n\n{settings.SCHOOL_NAME}"
                ),
                from_email=None, recipient_list=emails, fail_silently=True,
            )
            sent += 1
        messages.success(request, f"Reminders sent to the parents of {sent} students.")
        return redirect("balance_list")
    total = sum(r["balance"] for r in rows)
    return render(request, "fees/balances.html", {"rows": rows, "total": total})
