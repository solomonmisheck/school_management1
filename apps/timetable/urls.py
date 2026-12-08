from django.urls import path

from . import views

urlpatterns = [
    path("", views.timetable_home, name="timetable"),
    path("<int:section_id>/<int:day>/<int:period_id>/", views.slot_edit, name="slot_edit"),
]
