from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "School setup"
admin.site.site_title = "School setup"

urlpatterns = [
    path("setup/", admin.site.urls),
    path("", include("apps.accounts.urls")),
    path("", include("apps.dashboard.urls")),
    path("students/", include("apps.school.urls")),
    path("attendance/", include("apps.attendance.urls")),
    path("grades/", include("apps.grades.urls")),
    path("fees/", include("apps.fees.urls")),
    path("timetable/", include("apps.timetable.urls")),
    path("announcements/", include("apps.announcements.urls")),
]
