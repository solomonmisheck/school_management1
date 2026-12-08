from django import forms

from apps.school.models import GradeLevel, Student, Term

from .models import FeeStructure, InvoiceLine, Payment


class FeeStructureForm(forms.ModelForm):
    class Meta:
        model = FeeStructure
        fields = ["grade_level", "name", "amount"]


class CopyStructureForm(forms.Form):
    source_term = forms.ModelChoiceField(queryset=Term.objects.all(), label="Copy fee lines from")


class GenerateInvoicesForm(forms.Form):
    grade_level = forms.ModelChoiceField(queryset=GradeLevel.objects.all(), required=False, empty_label="All grade levels")
    due_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))


class InvoiceLineForm(forms.ModelForm):
    class Meta:
        model = InvoiceLine
        fields = ["description", "amount"]


class PaymentForm(forms.ModelForm):
    student = forms.ModelChoiceField(
        queryset=Student.objects.filter(status=Student.Status.ACTIVE),
        help_text="Search by name or admission number",
    )

    class Meta:
        model = Payment
        fields = ["student", "amount", "paid_on", "method", "reference", "notes"]
        widgets = {"paid_on": forms.DateInput(attrs={"type": "date"})}

    def clean(self):
        data = super().clean()
        method, reference = data.get("method"), (data.get("reference") or "").strip().upper()
        if method in (Payment.Method.MPESA, Payment.Method.BANK, Payment.Method.CHEQUE) and not reference:
            self.add_error("reference", "Enter the transaction code for this payment method.")
        if reference and Payment.objects.filter(method=method, reference=reference, voided=False).exists():
            self.add_error("reference", "A payment with this reference is already recorded.")
        data["reference"] = reference
        return data


class VoidPaymentForm(forms.Form):
    reason = forms.CharField(max_length=200, help_text="Why this payment is being voided")
