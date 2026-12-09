from collections import defaultdict

from django.contrib import messages
from django.db.models import Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from contracts.models import Contract
from core.permissions import admin_required
from timesheets.models import TimeEntry
from timesheets.weeks import parse_week, shift_week

from . import service
from .models import TimesheetExport


@admin_required
def export_week_list(request, year=None, week=None):
    if year is None:
        if request.GET.get("week"):  # from <input type="week">: "2026-W50"
            try:
                y, w = request.GET["week"].split("-W")
                return redirect("export_week_list", year=int(y), week=int(w))
            except ValueError:
                pass
        year, week = timezone.localdate().isocalendar()[:2]
    days = parse_week(year, week)
    contracts = list(service.contracts_in_week(year, week))
    hours = dict(
        TimeEntry.objects.filter(contract__in=contracts, date__range=(days[0], days[-1]))
        .values("contract")
        .annotate(total=Sum("duration_minutes"))
        .values_list("contract", "total")
    )
    versions = defaultdict(list)
    for export in TimesheetExport.objects.filter(iso_year=year, iso_week=week).order_by("-version"):
        versions[export.contract_id].append(export)
    rows = [
        {"contract": c, "minutes": hours.get(c.pk, 0), "versions": versions.get(c.pk, [])}
        for c in contracts
    ]
    prev_week, next_week = shift_week(year, week, -1), shift_week(year, week, 1)
    return render(
        request,
        "exports/week_list.html",
        {
            "rows": rows,
            "year": year,
            "week": week,
            "days": days,
            "prev_week": prev_week,
            "next_week": next_week,
            "missing": sum(1 for r in rows if not r["versions"]),
        },
    )


@admin_required
@require_POST
def export_single(request, year, week, contract_pk):
    parse_week(year, week)
    contract = get_object_or_404(Contract, pk=contract_pk)
    if service.locked_contract_ids([contract.pk], year, week):
        messages.info(request, _("This timesheet has already been exported."))
    else:
        days = service.week_days(year, week)
        if not contract.start_date <= days[-1] or not contract.end_date >= days[0]:
            raise Http404
        export = service.export_week(contract, year, week, by=request.user)
        messages.success(
            request,
            _("Exported %(name)s (version %(version)d). The week is now locked for the user.")
            % {"name": contract.user.full_name, "version": export.version},
        )
    return redirect("export_week_list", year=year, week=week)


@admin_required
@require_POST
def export_all(request, year, week):
    parse_week(year, week)
    content, created = service.bulk_export(year, week, by=request.user)
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="KW{week:02d}-{year}_all.pdf"'
    return response


@admin_required
def export_download(request, pk):
    export = get_object_or_404(TimesheetExport, pk=pk)
    return FileResponse(
        export.file.open("rb"),
        content_type="application/pdf",
        filename=export.file.name.rsplit("/", 1)[-1],
    )
