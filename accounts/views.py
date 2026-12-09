from django.conf import settings
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone, translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core.permissions import admin_required
from core.retention import upcoming_deletions
from timesheets.balance import contract_balance

from .forms import AdminUserCreateForm, AdminUserEditForm, MatriculationForm, SetupForm
from .models import User


@login_required
def setup(request):
    user = request.user
    if not user.must_complete_setup:
        return redirect("home")
    form = SetupForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        update_session_auth_hash(request, user)
        messages.success(request, _("Your account is ready."))
        return redirect("home")
    return render(request, "accounts/setup.html", {"form": form})


@login_required
def account(request):
    user = request.user
    matric_form = None if user.is_admin else MatriculationForm(instance=user, prefix="m")
    password_form = PasswordChangeForm(user, prefix="p")
    if request.method == "POST":
        if "save_matriculation" in request.POST and not user.is_admin:
            matric_form = MatriculationForm(request.POST, instance=user, prefix="m")
            if matric_form.is_valid():
                matric_form.save()
                messages.success(request, _("Matriculation number saved."))
                return redirect("account")
        elif "save_password" in request.POST:
            password_form = PasswordChangeForm(user, request.POST, prefix="p")
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, _("Password changed."))
                return redirect("account")
    return render(
        request,
        "accounts/account.html",
        {"matric_form": matric_form, "password_form": password_form},
    )


@require_POST
def set_language(request):
    lang = request.POST.get("language")
    if lang not in dict(settings.LANGUAGES):
        lang = settings.LANGUAGE_CODE
    if request.user.is_authenticated:
        request.user.language = lang
        request.user.save(update_fields=["language"])
    translation.activate(lang)
    next_url = request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = "/"
    response = redirect(next_url)
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, lang, max_age=365 * 24 * 3600, samesite="Lax")
    return response


# ---------------------------------------------------------------- admin views


@admin_required
def admin_users(request):
    today = timezone.localdate()
    show_admins = request.GET.get("show") == "admins"
    query = request.GET.get("q", "").strip()
    users = User.objects.filter(is_admin=show_admins).prefetch_related("contracts")
    if query:
        users = users.filter(
            Q(last_name__icontains=query)
            | Q(first_name__icontains=query)
            | Q(email__icontains=query)
            | Q(matriculation_number__icontains=query)
        )
    rows = []
    for user in users:
        contracts = list(user.contracts.all())
        current = sorted(
            (c for c in contracts if c.start_date <= today <= c.end_date), key=lambda c: c.start_date
        )
        upcoming = sorted((c for c in contracts if c.start_date > today), key=lambda c: c.start_date)
        past = sorted((c for c in contracts if c.end_date < today), key=lambda c: c.end_date, reverse=True)
        lines = (
            [(c, "current") for c in current]
            + [(c, "upcoming") for c in upcoming]
            + [(c, "past") for c in past]
        )
        rows.append(
            {
                "user": user,
                "contracts": [
                    {"contract": c, "status": status, "balance": contract_balance(c, today)}
                    for c, status in lines
                ],
            }
        )
    return render(
        request,
        "accounts/admin_users.html",
        {
            "rows": rows,
            "query": query,
            "show_admins": show_admins,
            "upcoming_deletions": upcoming_deletions(today),
        },
    )


@admin_required
def admin_user_create(request):
    form = AdminUserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.is_admin = form.cleaned_data["role"] == AdminUserCreateForm.ROLE_ADMIN
        user.must_complete_setup = True
        user.set_password(settings.INITIAL_PASSWORD)
        user.save()
        messages.success(
            request,
            _("User created. They can log in with their email and the initial password."),
        )
        return redirect("admin_user_detail", pk=user.pk)
    return render(request, "accounts/admin_user_form.html", {"form": form, "creating": True})


@admin_required
def admin_user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    today = timezone.localdate()
    contracts = [
        (c, contract_balance(c, today))
        for c in user.contracts.select_related("salary_category").order_by("-start_date")
    ]
    return render(
        request,
        "accounts/admin_user_detail.html",
        {"person": user, "contracts": contracts, "today": today},
    )


@admin_required
def admin_user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = AdminUserEditForm(request.POST or None, instance=user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Saved."))
        return redirect("admin_user_detail", pk=user.pk)
    return render(
        request, "accounts/admin_user_form.html", {"form": form, "person": user, "creating": False}
    )


@admin_required
@require_POST
def admin_user_reset_password(request, pk):
    user = get_object_or_404(User, pk=pk)
    user.set_password(settings.INITIAL_PASSWORD)
    user.must_complete_setup = True
    user.save()
    messages.success(request, _("Password reset to the initial password."))
    return redirect("admin_user_detail", pk=user.pk)
