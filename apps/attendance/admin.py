from django.contrib import admin

from .models import AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ["date", "student", "section", "status", "marked_by"]
    list_filter = ["status", "section", "date"]
    search_fields = ["student__first_name", "student__last_name", "student__admission_no"]
    date_hierarchy = "date"
