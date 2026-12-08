from django.contrib import admin

from .models import AcademicYear, ClassSection, Enrollment, GradeLevel, Student, Subject, TeachingAssignment, Term


class TermInline(admin.TabularInline):
    model = Term
    extra = 0


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ["name", "start_date", "end_date", "is_current"]
    inlines = [TermInline]


@admin.register(GradeLevel)
class GradeLevelAdmin(admin.ModelAdmin):
    list_display = ["name", "order", "stage"]
    list_editable = ["order"]


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["name", "code"]
    search_fields = ["name", "code"]


class TeachingAssignmentInline(admin.TabularInline):
    model = TeachingAssignment
    extra = 0


@admin.register(ClassSection)
class ClassSectionAdmin(admin.ModelAdmin):
    list_display = ["__str__", "academic_year", "class_teacher", "room"]
    list_filter = ["academic_year", "grade_level"]
    inlines = [TeachingAssignmentInline]


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["admission_no", "full_name", "gender", "status"]
    list_filter = ["status", "gender"]
    search_fields = ["admission_no", "first_name", "last_name", "upi"]
    filter_horizontal = ["guardians"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["student", "section", "academic_year"]
    list_filter = ["academic_year", "section"]
