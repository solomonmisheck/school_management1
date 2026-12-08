from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import Role
from apps.accounts.permissions import STAFF, role_required

from .forms import AnnouncementForm
from .models import Announcement


@login_required
def announcement_list(request):
    page = Paginator(Announcement.visible_to(request.user), 20).get_page(request.GET.get("page"))
    can_post = request.user.role in STAFF
    return render(request, "announcements/list.html", {"page": page, "can_post": can_post})


@role_required(*STAFF)
def announcement_create(request):
    form = AnnouncementForm(request.POST or None, user=request.user)
    if form.is_valid():
        a = form.save(commit=False)
        a.author = request.user
        a.save()
        messages.success(request, "Announcement posted.")
        return redirect("announcement_list")
    return render(request, "announcements/form.html", {"form": form})


@role_required(*STAFF)
def announcement_delete(request, pk):
    a = get_object_or_404(Announcement, pk=pk)
    if request.user.role != Role.ADMIN and a.author_id != request.user.id:
        raise PermissionDenied
    if request.method == "POST":
        a.delete()
        messages.success(request, "Announcement deleted.")
    return redirect("announcement_list")
