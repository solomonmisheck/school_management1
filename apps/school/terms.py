from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import Term

NO_TERM_MESSAGE = "No term has been set up yet. An admin can add one under School setup → Academic years."


def selected_term(request, required=True):
    """The term picked in ?term= (or a posted term), else the current term.

    When the school has no terms yet this raises 404 with a helpful message, so
    views never have to handle a missing term; pass required=False to get None.
    """
    term_id = request.GET.get("term") or request.POST.get("term")
    if term_id:
        if not str(term_id).isdigit():
            raise Http404("Unknown term.")
        return get_object_or_404(Term, pk=term_id)
    term = Term.current()
    if term is None and required:
        raise Http404(NO_TERM_MESSAGE)
    return term
