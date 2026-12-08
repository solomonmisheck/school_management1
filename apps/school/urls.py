from django.urls import path

from . import views

urlpatterns = [
    path("", views.student_list, name="student_list"),
    path("new/", views.student_create, name="student_create"),
    path("<int:pk>/", views.student_detail, name="student_detail"),
    path("<int:pk>/edit/", views.student_edit, name="student_edit"),
    path("classes/", views.section_list, name="section_list"),
    path("classes/<int:pk>/", views.section_detail, name="section_detail"),
]
