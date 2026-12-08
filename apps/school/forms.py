from django import forms

from apps.accounts.models import Role, User

from .models import AcademicYear, ClassSection, Enrollment, Student


class StudentForm(forms.ModelForm):
    section = forms.ModelChoiceField(
        queryset=ClassSection.objects.none(), required=False,
        help_text="Class for the current academic year",
    )
    guardians = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role=Role.PARENT), required=False,
        widget=forms.SelectMultiple(attrs={"size": 6}),
        help_text="Parent accounts linked to this student. Hold Ctrl to pick several.",
    )

    class Meta:
        model = Student
        fields = [
            "admission_no", "upi", "first_name", "middle_name", "last_name", "gender",
            "date_of_birth", "admission_date", "status", "guardians", "user", "medical_notes",
        ]
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "admission_date": forms.DateInput(attrs={"type": "date"}),
            "medical_notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.year = AcademicYear.current()
        self.fields["section"].queryset = ClassSection.objects.filter(academic_year=self.year).select_related("grade_level")
        if self.instance.pk:
            enrollment = self.instance.enrollments.filter(academic_year=self.year).first()
            if enrollment:
                self.fields["section"].initial = enrollment.section

    def save(self, commit=True):
        student = super().save(commit=commit)
        if commit:
            self.save_enrollment(student)
        return student

    def save_enrollment(self, student):
        section = self.cleaned_data.get("section")
        if section and self.year:
            Enrollment.objects.update_or_create(
                student=student, academic_year=self.year, defaults={"section": section},
            )
