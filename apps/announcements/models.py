from django.conf import settings
from django.db import models
from django.db.models import Q


class Announcement(models.Model):
    class Audience(models.TextChoices):
        EVERYONE = "everyone", "Whole school"
        STAFF = "staff", "Staff only"
        PARENTS = "parents", "Parents"
        STUDENTS = "students", "Students"
        SECTION = "section", "One class"

    title = models.CharField(max_length=150)
    body = models.TextField()
    audience = models.CharField(max_length=20, choices=Audience.choices, default=Audience.EVERYONE)
    section = models.ForeignKey("school.ClassSection", on_delete=models.CASCADE, null=True, blank=True, related_name="announcements")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def audience_label(self):
        return str(self.section) if self.audience == self.Audience.SECTION and self.section else self.get_audience_display()

    @classmethod
    def visible_to(cls, user):
        from apps.accounts.models import Role
        from apps.accounts.permissions import sections_for

        qs = cls.objects.select_related("author", "section__grade_level")
        if user.role == Role.ADMIN:
            return qs
        mine = Q(audience=cls.Audience.EVERYONE) | Q(audience=cls.Audience.SECTION, section__in=sections_for(user))
        if user.role in (Role.TEACHER, Role.DEPUTY, Role.BURSAR):
            mine |= Q(audience=cls.Audience.STAFF)
        if user.role == Role.PARENT:
            mine |= Q(audience=cls.Audience.PARENTS)
        if user.role == Role.STUDENT:
            mine |= Q(audience=cls.Audience.STUDENTS)
        return qs.filter(mine).distinct()
