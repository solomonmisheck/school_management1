"""Role checks used by every view.

Who can do what:
- Admin: everything, including fees.
- Bursar: all fee work (view and edit).
- Deputy head teacher: sees every class and learner, and fees read-only;
  teaches and runs their own class like a teacher.
- Teacher: their own classes and subjects; fees read-only for their own learners.
- Parent / Student: their own child / themselves.

`role_required` guards a view by role. The `*_for` helpers answer the
object-level questions: which students and sections a user may see.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import FEE_EDITORS, FEE_VIEWERS, SCHOOL_WIDE, TEACHING_ROLES, Role

STAFF = (Role.ADMIN, Role.DEPUTY, Role.TEACHER)


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


fee_viewer_required = role_required(*FEE_VIEWERS)
fee_editor_required = role_required(*FEE_EDITORS)


def sections_for(user):
    """Class sections this user can see."""
    from apps.school.models import ClassSection

    qs = ClassSection.objects.select_related("grade_level", "academic_year")
    if user.role in SCHOOL_WIDE:
        return qs
    if user.role == Role.TEACHER:
        return (qs.filter(class_teacher=user) | qs.filter(teaching_assignments__teacher=user)).distinct()
    if user.role == Role.PARENT:
        return qs.filter(enrollments__student__guardians=user).distinct()
    if user.role == Role.STUDENT:
        return qs.filter(enrollments__student__user=user).distinct()
    return qs.none()


def teaching_sections_for(user):
    """Sections the user teaches or is class teacher of (deputies included)."""
    from apps.school.models import ClassSection

    if user.role not in TEACHING_ROLES:
        return ClassSection.objects.none()
    qs = ClassSection.objects.select_related("grade_level", "academic_year")
    return (qs.filter(class_teacher=user) | qs.filter(teaching_assignments__teacher=user)).distinct()


def students_for(user):
    """Students whose records this user can see."""
    from apps.school.models import Student

    qs = Student.objects.all()
    if user.role in SCHOOL_WIDE or user.role == Role.BURSAR:
        return qs
    if user.role == Role.TEACHER:
        sections = sections_for(user).values("id")
        return qs.filter(enrollments__section__in=sections).distinct()
    if user.role == Role.PARENT:
        return qs.filter(guardians=user)
    if user.role == Role.STUDENT:
        return qs.filter(user=user)
    return qs.none()


def can_view_student(user, student):
    return students_for(user).filter(pk=student.pk).exists()


def can_view_student_fees(user, student):
    """Fee viewers within their learners, and parents for their own children."""
    if user.role in FEE_VIEWERS or user.role == Role.PARENT:
        return can_view_student(user, student)
    return False


def teaches_subject(user, section, subject):
    if user.role == Role.ADMIN:
        return True
    return section.teaching_assignments.filter(teacher=user, subject=subject).exists()


def is_class_teacher(user, section):
    return user.role == Role.ADMIN or section.class_teacher_id == user.id
