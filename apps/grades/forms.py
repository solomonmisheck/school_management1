from django import forms

from .models import Assessment, ReportCard


class AssessmentForm(forms.ModelForm):
    class Meta:
        model = Assessment
        fields = ["name", "kind", "date", "max_score", "weight"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"})}


class ReportCardCommentForm(forms.ModelForm):
    class Meta:
        model = ReportCard
        fields = ["class_teacher_comment", "head_teacher_comment"]
        widgets = {
            "class_teacher_comment": forms.Textarea(attrs={"rows": 3}),
            "head_teacher_comment": forms.Textarea(attrs={"rows": 3}),
        }
