"""Fees, managed entirely by the bursar.

Each student has one running account: invoices add to it and payments reduce
it. Payments are never deleted. A mistake is voided with a reason, so the
record stays for audit.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone


class FeeStructure(models.Model):
    """One fee line for a grade level in a term, e.g. Grade 5, Term 1, Tuition, KES 15,000."""

    term = models.ForeignKey("school.Term", on_delete=models.PROTECT, related_name="fee_structures")
    grade_level = models.ForeignKey("school.GradeLevel", on_delete=models.PROTECT, related_name="fee_structures")
    name = models.CharField(max_length=100, help_text="e.g. Tuition, Lunch, Activity fee")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])

    class Meta:
        ordering = ["term", "grade_level__order", "name"]
        unique_together = [("term", "grade_level", "name")]

    def __str__(self):
        return f"{self.grade_level} {self.term}: {self.name}"


class Counter(models.Model):
    """Gap-free sequence numbers for invoices and receipts."""

    key = models.CharField(max_length=30, unique=True)
    value = models.PositiveIntegerField(default=0)

    @classmethod
    def next(cls, key):
        with transaction.atomic():
            counter, _ = cls.objects.select_for_update().get_or_create(key=key)
            counter.value += 1
            counter.save(update_fields=["value"])
            return counter.value


class Invoice(models.Model):
    student = models.ForeignKey("school.Student", on_delete=models.PROTECT, related_name="invoices")
    term = models.ForeignKey("school.Term", on_delete=models.PROTECT, related_name="invoices")
    number = models.CharField(max_length=30, unique=True, editable=False)
    issued_on = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    class Meta:
        unique_together = [("student", "term")]
        ordering = ["-issued_on", "-id"]

    def __str__(self):
        return self.number

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = f"INV-{self.term.academic_year.name}-{Counter.next('invoice'):05d}"
        super().save(*args, **kwargs)

    @property
    def total(self):
        return sum((line.amount for line in self.lines.all()), Decimal(0))


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=100)
    amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Use a negative amount for a bursary, sponsorship or discount",
    )

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.description}: {self.amount}"


class Payment(models.Model):
    class Method(models.TextChoices):
        MPESA = "mpesa", "M-Pesa"
        BANK = "bank", "Bank deposit / transfer"
        CASH = "cash", "Cash"
        CHEQUE = "cheque", "Cheque"

    student = models.ForeignKey("school.Student", on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    paid_on = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.MPESA)
    reference = models.CharField(max_length=50, blank=True, help_text="M-Pesa code, bank slip or cheque number")
    receipt_no = models.CharField(max_length=30, unique=True, editable=False)
    notes = models.CharField(max_length=200, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="payments_received")
    created_at = models.DateTimeField(auto_now_add=True)
    voided = models.BooleanField(default=False)
    void_reason = models.CharField(max_length=200, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="payments_voided")
    voided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-paid_on", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["method", "reference"], condition=~models.Q(reference="") & models.Q(voided=False),
                name="unique_active_payment_reference",
            )
        ]

    def __str__(self):
        return f"{self.receipt_no} {self.student} {self.amount}"

    def save(self, *args, **kwargs):
        if not self.receipt_no:
            self.receipt_no = f"RCT-{Counter.next('receipt'):06d}"
        super().save(*args, **kwargs)
