from django.contrib import admin

from .models import Period, TimetableSlot


@admin.register(Period)
class PeriodAdmin(admin.ModelAdmin):
    list_display = ["number", "start_time", "end_time", "label"]


@admin.register(TimetableSlot)
class TimetableSlotAdmin(admin.ModelAdmin):
    list_display = ["section", "day", "period", "subject", "teacher", "room"]
    list_filter = ["section", "day", "teacher"]
