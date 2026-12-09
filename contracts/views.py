from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from accounts.models import User
from core.permissions import admin_required

from .forms import ContractForm, SalaryCategoryForm
from .models import Contract, SalaryCategory


@admin_required
def contract_create(request, user_pk):
    person = get_object_or_404(User, pk=user_pk, is_admin=False)
    if not SalaryCategory.objects.exists():
        messages.warning(request, _("Please create a salary category first."))
        return redirect("admin_settings")
    form = ContractForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        contract = form.save(commit=False)
        contract.user = person
        contract.save()
        messages.success(request, _("Contract created."))
        return redirect("admin_user_detail", pk=person.pk)
    return render(request, "contracts/contract_form.html", {"form": form, "person": person})


@admin_required
def contract_edit(request, pk):
    contract = get_object_or_404(Contract, pk=pk)
    form = ContractForm(request.POST or None, instance=contract)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Contract saved."))
        return redirect("admin_user_detail", pk=contract.user_id)
    return render(
        request,
        "contracts/contract_form.html",
        {"form": form, "person": contract.user, "contract": contract},
    )


@admin_required
def category_create(request):
    form = SalaryCategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Salary category saved."))
        return redirect("admin_settings")
    return render(request, "contracts/category_form.html", {"form": form})


@admin_required
def category_edit(request, pk):
    category = get_object_or_404(SalaryCategory, pk=pk)
    form = SalaryCategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Salary category saved."))
        return redirect("admin_settings")
    return render(
        request, "contracts/category_form.html", {"form": form, "category": category}
    )


@admin_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(SalaryCategory, pk=pk)
    if category.contract_set.exists():
        messages.error(request, _("This category is used by contracts and cannot be deleted."))
    else:
        category.delete()
        messages.success(request, _("Salary category deleted."))
    return redirect("admin_settings")
