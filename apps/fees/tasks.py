from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task
def send_balance_reminders(student_ids):
    """Email the parents of each student who still owes fees. Runs in the background when Redis is configured."""
    from apps.school.models import Student

    from .services import balances

    students = Student.objects.filter(id__in=student_ids).prefetch_related("guardians")
    sent = 0
    for row in balances(students):
        if row["balance"] <= 0:
            continue
        student = row["student"]
        emails = [g.email for g in student.guardians.all() if g.email]
        if not emails:
            continue
        send_mail(
            subject=f"Fee balance for {student.full_name}",
            message=(
                f"Dear parent,\n\nThe fee balance for {student.full_name} (Adm. {student.admission_no}) "
                f"is {settings.CURRENCY} {row['balance']:,.2f}.\n\nPlease pay at your earliest convenience and keep "
                f"the M-Pesa or bank reference. Contact the bursar's office with any questions.\n\n{settings.SCHOOL_NAME}"
            ),
            from_email=None, recipient_list=emails, fail_silently=True,
        )
        sent += 1
    return sent
