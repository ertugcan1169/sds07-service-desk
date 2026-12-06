from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import role_required
from .forms import AdminUserCreateForm, AdminUserUpdateForm
from .models import User


@login_required
def home(request):
    return render(request, "home.html")


@role_required(User.Role.ADMIN)
def user_list(request):
    users = User.objects.all().order_by("username")
    query = request.GET.get("q", "").strip()
    role_filter = request.GET.get("role", "").strip()

    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    if role_filter:
        users = users.filter(role=role_filter)

    return render(
        request,
        "accounts/user_list.html",
        {
            "users": users,
            "query": query,
            "role_filter": role_filter,
            "roles": User.Role.choices,
        },
    )


@role_required(User.Role.ADMIN)
def user_create(request):
    if request.method == "POST":
        form = AdminUserCreateForm(request.POST)
        if form.is_valid():
            new_user = form.save()
            messages.success(request, f"User '{new_user.username}' created.")
            return redirect("accounts:user_list")
    else:
        form = AdminUserCreateForm()

    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "title": "Create user", "submit_label": "Create user"},
    )


@role_required(User.Role.ADMIN)
def user_edit(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        form = AdminUserUpdateForm(request.POST, instance=target_user)
        if form.is_valid():
            form.save()
            messages.success(request, f"User '{target_user.username}' updated.")
            return redirect("accounts:user_list")
    else:
        form = AdminUserUpdateForm(instance=target_user)

    return render(
        request,
        "accounts/user_form.html",
        {
            "form": form,
            "target_user": target_user,
            "title": f"Edit user: {target_user.username}",
            "submit_label": "Save changes",
        },
    )


@role_required(User.Role.ADMIN)
@require_POST
def user_toggle_active(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    if target_user == request.user:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect("accounts:user_list")

    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=["is_active"])
    state = "activated" if target_user.is_active else "deactivated"
    messages.success(request, f"User '{target_user.username}' {state}.")
    return redirect("accounts:user_list")
