from django.urls import path

from . import views

urlpatterns = [
    path("", views.gradebook_home, name="gradebook_home"),
    path("<int:section_id>/<int:subject_id>/", views.gradebook, name="gradebook"),
    path("<int:section_id>/<int:subject_id>/assessments/new/", views.assessment_form, name="assessment_create"),
    path("<int:section_id>/<int:subject_id>/assessments/<int:pk>/", views.assessment_form, name="assessment_edit"),
    path("class/<int:section_id>/reports/", views.section_reports, name="section_reports"),
    path("report/<int:student_id>/<int:term_id>/", views.report_card, name="report_card"),
    path("report/<int:student_id>/<int:term_id>/pdf/", views.report_card_pdf, name="report_card_pdf"),
]
