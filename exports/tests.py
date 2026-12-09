from datetime import date, time

import pytest

from exports.models import TimesheetExport
from exports.service import bulk_export, export_week
from timesheets.models import TimeEntry


@pytest.mark.django_db
def test_export_creates_pdf_and_versions(student, admin_user, make_contract):
    c = make_contract(student)
    TimeEntry.objects.create(contract=c, date=date(2026, 12, 28), start=time(9), end=time(12), comment="Ünïcödé ✓ ćšž")
    e1 = export_week(c, 2026, 53, by=admin_user)  # week spanning Dec/Jan
    e2 = export_week(c, 2026, 53, by=admin_user)
    assert (e1.version, e2.version) == (1, 2)
    assert e1.file.read().startswith(b"%PDF")


@pytest.mark.django_db
def test_bulk_export_only_creates_missing(student, admin_user, make_contract):
    c1 = make_contract(student)
    c2 = make_contract(student, description="Second")
    export_week(c1, 2026, 50)
    content, created = bulk_export(2026, 50, by=admin_user)
    assert created == 1 and content.startswith(b"%PDF")
    assert TimesheetExport.objects.filter(contract=c1).count() == 1
    assert TimesheetExport.objects.filter(contract=c2).count() == 1


@pytest.mark.django_db
def test_downloads_admin_only(client, student, admin_user, make_contract):
    c = make_contract(student)
    export = export_week(c, 2026, 50)
    client.force_login(student)
    assert client.get(f"/manage/exports/file/{export.pk}/").status_code == 403
    client.force_login(admin_user)
    assert client.get(f"/manage/exports/file/{export.pk}/").status_code == 200
    assert client.get("/manage/exports/2026/50/").status_code == 200
    resp = client.post("/manage/exports/2026/50/all/")
    assert resp["Content-Type"] == "application/pdf"


@pytest.mark.django_db
def test_deleting_export_removes_file(student, make_contract):
    c = make_contract(student)
    export = export_week(c, 2026, 50)
    path = export.file.path
    student.delete()
    import os

    assert not os.path.exists(path)
