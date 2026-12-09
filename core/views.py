from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from contracts.models import SalaryCategory

from .models import AppSettings
from .permissions import admin_required
from .retention import upcoming_deletions


@login_required
def home(request):
    return redirect("admin_users" if request.user.is_admin else "dashboard")


@admin_required
def admin_settings(request):
    return render(
        request,
        "core/settings.html",
        {
            "categories": SalaryCategory.objects.all(),
            "app_settings": AppSettings.load(),
            "upcoming_deletions": upcoming_deletions(timezone.localdate()),
        },
    )


@admin_required
@require_POST
def toggle_auto_delete(request):
    app_settings = AppSettings.load()
    app_settings.auto_delete_enabled = request.POST.get("enabled") == "1"
    app_settings.save()
    if app_settings.auto_delete_enabled:
        messages.success(request, _("Automatic deletion is now enabled."))
    else:
        messages.warning(request, _("Automatic deletion is now disabled."))
    return redirect("admin_settings")
