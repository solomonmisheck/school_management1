from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import UserForm
from .models import Role, User
from .permissions import role_required


@role_required(Role.ADMIN)
def user_list(request):
    users = User.objects.all()
    role = request.GET.get("role")
    q = request.GET.get("q", "").strip()
    if role:
        users = users.filter(role=role)
    if q:
        users = users.filter(first_name__icontains=q) | users.filter(last_name__icontains=q) | users.filter(email__icontains=q)
    return render(request, "accounts/user_list.html", {"users": users, "roles": Role.choices, "role": role, "q": q})


@role_required(Role.ADMIN)
def user_create(request):
    form = UserForm(request.POST or None, initial={"role": request.GET.get("role", Role.TEACHER)})
    if form.is_valid():
        user = form.save()
        messages.success(request, f"Account created for {user}.")
        return redirect("user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": "New user"})


@role_required(Role.ADMIN)
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = UserForm(request.POST or None, instance=user)
    if form.is_valid():
        form.save()
        messages.success(request, f"Saved {user}.")
        return redirect("user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": f"Edit {user}"})
