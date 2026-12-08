from django import forms

from apps.accounts.models import TEACHING_ROLES, User

from .models import TimetableSlot


class SlotForm(forms.ModelForm):
    class Meta:
        model = TimetableSlot
        fields = ["subject", "teacher", "room"]

    def __init__(self, *args, section=None, day=None, period=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = User.objects.filter(role__in=TEACHING_ROLES, is_active=True)
        if section is not None:
            self.instance.section, self.instance.day, self.instance.period = section, day, period
            if not self.instance.pk:
                self.fields["room"].initial = section.room
