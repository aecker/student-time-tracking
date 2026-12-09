from collections import OrderedDict

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import User
from contracts.models import Contract
from core.permissions import admin_required, student_required
from exports import service as export_service

from .balance import contract_balance
from .forms import TemplateFormSet, TimeEntryForm, WeekFormSet
from .models import TemplateBlock, TimeEntry
from .weeks import parse_week, shift_week


@student_required
def dashboard(request):
    user = request.user
    today = timezone.localdate()
    contracts = list(user.contracts.select_related("salary_category").order_by("-start_date"))
    cards = [(c, contract_balance(c, today)) for c in contracts]

    locked = export_service.locked_weeks([c.pk for c in contracts])
    weeks = OrderedDict()
    entries = (
        TimeEntry.objects.filter(contract__user=user)
        .select_related("contract")
        .order_by("-date", "start")
    )
    for entry in entries:
        y, w = entry.iso_week
        group = weeks.setdefault(
            (y, w),
            {"year": y, "week": w, "monday": parse_week(y, w)[0], "entries": [], "total": 0, "locked": True},
        )
        entry.locked = (entry.contract_id, y, w) in locked
        group["entries"].append(entry)
        group["total"] += entry.duration_minutes
        group["locked"] = group["locked"] and entry.locked
    for group in weeks.values():
        group["entries"].reverse()  # chronological within a week
    current_week = today.isocalendar()[:2]
    return render(
        request,
        "timesheets/dashboard.html",
        {"cards": cards, "weeks": list(weeks.values()), "current_week": current_week, "today": today},
    )


def _week_page(request, person, year, week, admin_mode):
    days = parse_week(year, week)
    week_contracts = list(
        person.contracts.active_between(days[0], days[-1]).select_related("salary_category")
    )
    contract_ids = [c.pk for c in week_contracts]
    locked_ids = export_service.locked_contract_ids(contract_ids, year, week)

    week_entries = TimeEntry.objects.filter(
        contract__user=person, date__range=(days[0], days[-1])
    ).select_related("contract")
    if admin_mode:
        editable_qs, fixed = week_entries, []
    else:
        editable_qs = week_entries.exclude(contract_id__in=locked_ids)
        fixed = list(week_entries.filter(contract_id__in=locked_ids))

    form_kwargs = {"week_contracts": week_contracts, "locked_ids": locked_ids, "admin_mode": admin_mode}
    formset = WeekFormSet(
        request.POST or None,
        queryset=editable_qs,
        days=days,
        fixed_entries=fixed,
        form_kwargs=form_kwargs,
    )

    if request.method == "POST" and formset.is_valid():
        with transaction.atomic():
            touched = set()
            for form in formset.forms:
                if form.has_changed() and form.instance.pk and "contract" in form.changed_data:
                    touched.add(form.initial.get("contract"))
            for obj in formset.save(commit=False):
                obj.updated_by = request.user
                obj.save()
                touched.add(obj.contract_id)
            for obj in formset.deleted_objects:
                touched.add(obj.contract_id)
                obj.delete()
            reexported = []
            if admin_mode:
                for contract in week_contracts:
                    if contract.pk in locked_ids and contract.pk in touched:
                        export = export_service.export_week(contract, year, week, by=request.user)
                        reexported.append(export)
        messages.success(request, _("Saved."))
        for export in reexported:
            messages.info(
                request,
                _("The timesheet for “%(contract)s” was exported again as version %(version)d.")
                % {"contract": export.contract.description, "version": export.version},
            )
        return redirect(request.path)

    day_rows = []
    for day in days:
        forms = [f for f in formset.forms if f.day == day]
        forms.sort(key=lambda f: str(f["start"].value() or "99"))
        new_form = TimeEntryForm(
            prefix=formset.add_prefix("__prefix__"),
            initial={"date": day},
            **form_kwargs,
        )
        day_rows.append(
            {
                "date": day,
                "forms": forms,
                "fixed": [e for e in fixed if e.date == day],
                "new_form": new_form,
                "can_add": bool(new_form.contract_options(day)),
                "has_contract": any(c.is_active_on(day) for c in week_contracts),
                "errors": formset.day_errors.get(day, []),
            }
        )

    prev_week, next_week = shift_week(year, week, -1), shift_week(year, week, 1)
    if admin_mode:
        nav = lambda y, w: reverse("admin_week", args=[person.pk, y, w])  # noqa: E731
    else:
        nav = lambda y, w: reverse("week", args=[y, w])  # noqa: E731
    today = timezone.localdate()
    return render(
        request,
        "timesheets/week.html",
        {
            "person": person,
            "admin_mode": admin_mode,
            "formset": formset,
            "day_rows": day_rows,
            "year": year,
            "week": week,
            "days": days,
            "week_contracts": week_contracts,
            "multi_contract": len(week_contracts) > 1,
            "locked_contracts": [c for c in week_contracts if c.pk in locked_ids],
            "prev_url": nav(*prev_week),
            "next_url": nav(*next_week),
            "today_url": nav(*today.isocalendar()[:2]),
        },
    )


@student_required
def week_view(request, year=None, week=None):
    if year is None:
        year, week = timezone.localdate().isocalendar()[:2]
    return _week_page(request, request.user, year, week, admin_mode=False)


@admin_required
def admin_week_view(request, pk, year=None, week=None):
    person = get_object_or_404(User, pk=pk, is_admin=False)
    if year is None:
        year, week = timezone.localdate().isocalendar()[:2]
    return _week_page(request, person, year, week, admin_mode=True)


@student_required
def template_list(request):
    today = timezone.localdate()
    contracts = request.user.contracts.filter(end_date__gte=today).order_by("start_date")
    return render(request, "timesheets/template_list.html", {"contracts": contracts})


@student_required
def template_edit(request, contract_pk):
    today = timezone.localdate()
    contract = get_object_or_404(
        Contract, pk=contract_pk, user=request.user, end_date__gte=today
    )
    others = TemplateBlock.objects.filter(
        contract__user=request.user,
        contract__start_date__lte=contract.end_date,
        contract__end_date__gte=contract.start_date,
    ).exclude(contract=contract)
    formset = TemplateFormSet(
        request.POST or None,
        queryset=contract.template_blocks.all(),
        other_blocks=others,
        prefix="tpl",
    )
    if request.method == "POST" and formset.is_valid():
        with transaction.atomic():
            for obj in formset.save(commit=False):
                obj.contract = contract
                obj.save()
            for obj in formset.deleted_objects:
                obj.delete()
        messages.success(request, _("Template saved. It applies to weeks that have not been pre-filled yet."))
        return redirect("template_edit", contract_pk=contract.pk)

    def weekday_of(form):
        value = form["weekday"].value()
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    weekdays = []
    for num, label in TemplateBlock.WEEKDAYS:
        weekdays.append(
            {
                "num": num,
                "label": label,
                "forms": [f for f in formset.forms if weekday_of(f) == num],
                "new_form": formset.form(prefix=formset.add_prefix("__prefix__"), initial={"weekday": num}),
                "errors": formset.day_errors.get(num, []),
            }
        )
    return render(
        request,
        "timesheets/template_edit.html",
        {"contract": contract, "formset": formset, "weekdays": weekdays},
    )
