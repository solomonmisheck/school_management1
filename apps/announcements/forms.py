from django import forms

from apps.accounts.models import Role
from apps.accounts.permissions import sections_for
from apps.school.models import AcademicYear

from .models import Announcement


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["title", "body", "audience", "section"]
        widgets = {"body": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["section"].queryset = sections_for(user).filter(academic_year=AcademicYear.current())
        self.fields["section"].required = False
        if user.role == Role.TEACHER:
            # Teachers post only to their own classes.
            self.fields["audience"].choices = [(Announcement.Audience.SECTION, "One of my classes")]
            self.fields["audience"].initial = Announcement.Audience.SECTION

    def clean(self):
        data = super().clean()
        if data.get("audience") == Announcement.Audience.SECTION and not data.get("section"):
            self.add_error("section", "Choose the class this is for.")
        if data.get("audience") != Announcement.Audience.SECTION:
            data["section"] = None
        return data
