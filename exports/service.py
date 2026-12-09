from datetime import date, timedelta

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Max

from contracts.models import Contract

from .models import TimesheetExport


def week_days(iso_year: int, iso_week: int) -> list[date]:
    """Monday to Friday of an ISO week. Raises ValueError for invalid weeks."""
    monday = date.fromisocalendar(iso_year, iso_week, 1)
    return [monday + timedelta(days=i) for i in range(5)]


def contracts_in_week(iso_year: int, iso_week: int):
    days = week_days(iso_year, iso_week)
    return (
        Contract.objects.active_between(days[0], days[-1])
        .select_related("user", "salary_category")
        .order_by("user__last_name", "user__first_name", "start_date")
    )


def locked_contract_ids(contract_ids, iso_year: int, iso_week: int) -> set[int]:
    return set(
        TimesheetExport.objects.filter(
            contract_id__in=list(contract_ids), iso_year=iso_year, iso_week=iso_week
        ).values_list("contract_id", flat=True)
    )


def locked_weeks(contract_ids) -> set[tuple[int, int, int]]:
    """All (contract_id, iso_year, iso_week) that have been exported."""
    return set(
        TimesheetExport.objects.filter(contract_id__in=list(contract_ids))
        .values_list("contract_id", "iso_year", "iso_week")
        .distinct()
    )


def is_locked(contract, day: date) -> bool:
    iso_year, iso_week, _ = day.isocalendar()
    return TimesheetExport.objects.filter(
        contract=contract, iso_year=iso_year, iso_week=iso_week
    ).exists()


def latest_exports(iso_year: int, iso_week: int) -> dict[int, TimesheetExport]:
    latest = {}
    for export in TimesheetExport.objects.filter(iso_year=iso_year, iso_week=iso_week).order_by(
        "contract_id", "version"
    ):
        latest[export.contract_id] = export
    return latest


def _filename(contract, iso_year, iso_week, version):
    user = contract.user
    safe = "".join(ch if ch.isalnum() else "-" for ch in f"{user.last_name}-{user.first_name}")
    return f"KW{iso_week:02d}-{iso_year}_{safe}_contract{contract.pk}_v{version}.pdf"


@transaction.atomic
def export_week(contract, iso_year: int, iso_week: int, by=None) -> TimesheetExport:
    """Create the next PDF version for a contract's week. This locks the week."""
    from .pdf import build_pdf

    current = (
        TimesheetExport.objects.filter(contract=contract, iso_year=iso_year, iso_week=iso_week)
        .aggregate(m=Max("version"))["m"]
        or 0
    )
    export = TimesheetExport(
        contract=contract,
        iso_year=iso_year,
        iso_week=iso_week,
        version=current + 1,
        created_by=by,
    )
    content = build_pdf([export])
    export.file.save(_filename(contract, iso_year, iso_week, export.version), ContentFile(content), save=False)
    export.save()
    return export


def bulk_export(iso_year: int, iso_week: int, by=None) -> tuple[bytes, int]:
    """Export every contract active in the week and return one merged PDF.

    Contracts that were already exported keep their latest version (no new
    version is created); the others get version 1. Returns (pdf bytes, number
    of new exports).
    """
    from .pdf import build_pdf

    latest = latest_exports(iso_year, iso_week)
    exports = []
    created = 0
    for contract in contracts_in_week(iso_year, iso_week):
        export = latest.get(contract.pk)
        if export is None:
            export = export_week(contract, iso_year, iso_week, by)
            created += 1
        exports.append(export)
    return build_pdf(exports), created
