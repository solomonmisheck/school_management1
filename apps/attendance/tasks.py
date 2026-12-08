from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task
def notify_absences(record_ids):
    """Email each absent student's parents. Runs in the background when Redis is configured."""
    from .models import AttendanceRecord

    records = AttendanceRecord.objects.filter(id__in=record_ids, status=AttendanceRecord.Status.ABSENT)
    sent = 0
    for record in records.select_related("student", "section"):
        emails = [g.email for g in record.student.guardians.all() if g.email]
        if not emails:
            continue
        send_mail(
            subject=f"{record.student.first_name} was absent on {record.date:%d %b %Y}",
            message=(
                f"Dear parent,\n\n{record.student.full_name} ({record.section}) was marked absent "
                f"on {record.date:%A %d %B %Y}.\n\nIf this is unexpected, please contact the class teacher.\n\n"
                f"{settings.SCHOOL_NAME}"
            ),
            from_email=None,
            recipient_list=emails,
            fail_silently=True,
        )
        sent += 1
    return sent
