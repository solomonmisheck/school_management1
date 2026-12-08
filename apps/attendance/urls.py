from django.urls import path

from . import views

urlpatterns = [
    path("", views.attendance_home, name="attendance_home"),
    path("class/<int:section_id>/", views.take_attendance, name="take_attendance"),
    path("class/<int:section_id>/report/", views.section_report, name="attendance_report"),
]
