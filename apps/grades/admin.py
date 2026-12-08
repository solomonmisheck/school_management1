from django.contrib import admin

from .models import Assessment, GradeBand, ReportCard


@admin.register(GradeBand)
class GradeBandAdmin(admin.ModelAdmin):
    list_display = ["scheme", "code", "label", "min_score", "points"]
    list_filter = ["scheme"]
    list_editable = ["min_score", "points"]


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ["name", "subject", "section", "term", "kind", "max_score", "weight", "date"]
    list_filter = ["term", "kind", "subject"]


@admin.register(ReportCard)
class ReportCardAdmin(admin.ModelAdmin):
    list_display = ["student", "term", "published"]
    list_filter = ["term", "published"]
