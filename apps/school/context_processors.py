from django.conf import settings


def school(request):
    from .models import Term

    return {
        "SCHOOL_NAME": settings.SCHOOL_NAME,
        "CURRENCY": settings.CURRENCY,
        "current_term": Term.current() if request.user.is_authenticated else None,
    }
