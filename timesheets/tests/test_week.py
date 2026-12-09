from datetime import date, time

import pytest

from exports.models import TimesheetExport
from exports.service import export_week
from timesheets.models import TemplateBlock, TimeEntry
from timesheets.prefill import prefill_week

YEAR, WEEK = 2026, 50  # Mon 7 Dec – Fri 11 Dec 2026
MONDAY = date(2026, 12, 7)


def rows_payload(rows, initial=0, prefix="form"):
    data = {
        f"{prefix}-TOTAL_FORMS": str(len(rows)),
        f"{prefix}-INITIAL_FORMS": str(initial),
        f"{prefix}-MIN_NUM_FORMS": "0",
        f"{prefix}-MAX_NUM_FORMS": "1000",
    }
    for i, row in enumerate(rows):
        for key, value in row.items():
            data[f"{prefix}-{i}-{key}"] = value
    return data


def row(day, start, end, contract, ps="", pe="", **extra):
    return {"date": day.isoformat(), "contract": str(contract.pk), "start": start, "end": end,
            "pause_start": ps, "pause_end": pe, "comment": "", **extra}


@pytest.mark.django_db
def test_student_saves_valid_week(client, student, make_contract):
    c = make_contract(student)
    client.force_login(student)
    resp = client.post(f"/week/{YEAR}/{WEEK}/", rows_payload([row(MONDAY, "09:00", "12:00", c)]))
    assert resp.status_code == 302
    entry = TimeEntry.objects.get()
    assert entry.duration_minutes == 180 and entry.updated_by == student


@pytest.mark.django_db
def test_constraint_violation_blocks_saving(client, student, make_contract):
    c = make_contract(student)
    client.force_login(student)
    resp = client.post(f"/week/{YEAR}/{WEEK}/", rows_payload([row(MONDAY, "08:00", "15:00", c)]))
    assert resp.status_code == 200
    assert "break" in resp.content.decode()
    assert not TimeEntry.objects.exists()


@pytest.mark.django_db
def test_ten_hours_across_two_contracts(client, student, make_contract):
    c1 = make_contract(student)
    c2 = make_contract(student, description="Second")
    client.force_login(student)
    rows = [row(MONDAY, "08:00", "14:00", c1), row(MONDAY, "14:30", "19:30", c2)]
    resp = client.post(f"/week/{YEAR}/{WEEK}/", rows_payload(rows))
    assert resp.status_code == 200 and not TimeEntry.objects.exists()


@pytest.mark.django_db
def test_no_entries_outside_contract(client, student, make_contract):
    c = make_contract(student, start=date(2026, 12, 9))
    client.force_login(student)
    resp = client.post(f"/week/{YEAR}/{WEEK}/", rows_payload([row(MONDAY, "09:00", "12:00", c)]))
    assert resp.status_code == 200 and not TimeEntry.objects.exists()


@pytest.mark.django_db
def test_locked_week_is_read_only_for_student(client, student, admin_user, make_contract):
    c = make_contract(student)
    e = TimeEntry.objects.create(contract=c, date=MONDAY, start=time(9), end=time(12))
    export_week(c, YEAR, WEEK, by=admin_user)
    client.force_login(student)
    # trying to add a new entry for the locked contract fails
    resp = client.post(f"/week/{YEAR}/{WEEK}/", rows_payload([row(date(2026, 12, 8), "09:00", "10:00", c)]))
    assert resp.status_code == 200
    assert TimeEntry.objects.count() == 1
    # locked entry still counts for daily limits: overlapping new block is rejected anyway
    page = client.get(f"/week/{YEAR}/{WEEK}/").content.decode()
    assert "🔒" in page and f'value="{e.pk}"' not in page


@pytest.mark.django_db
def test_admin_edit_of_locked_week_reexports(client, student, admin_user, make_contract):
    c = make_contract(student)
    e = TimeEntry.objects.create(contract=c, date=MONDAY, start=time(9), end=time(12))
    export_week(c, YEAR, WEEK, by=admin_user)
    client.force_login(admin_user)
    data = rows_payload([{**row(MONDAY, "09:00", "13:00", c), "id": str(e.pk)}], initial=1)
    resp = client.post(f"/manage/users/{student.pk}/week/{YEAR}/{WEEK}/", data)
    assert resp.status_code == 302
    e.refresh_from_db()
    assert e.duration_minutes == 240
    versions = list(TimesheetExport.objects.values_list("version", flat=True).order_by("version"))
    assert versions == [1, 2]


@pytest.mark.django_db
def test_admin_save_without_changes_does_not_reexport(client, student, admin_user, make_contract):
    c = make_contract(student)
    e = TimeEntry.objects.create(contract=c, date=MONDAY, start=time(9), end=time(12))
    export_week(c, YEAR, WEEK, by=admin_user)
    client.force_login(admin_user)
    data = rows_payload([{**row(MONDAY, "09:00", "12:00", c), "id": str(e.pk)}], initial=1)
    client.post(f"/manage/users/{student.pk}/week/{YEAR}/{WEEK}/", data)
    assert TimesheetExport.objects.count() == 1


@pytest.mark.django_db
def test_prefill_once_and_skips_busy_days(student, make_contract):
    c = make_contract(student)
    TemplateBlock.objects.create(contract=c, weekday=0, start=time(9), end=time(12))
    TemplateBlock.objects.create(contract=c, weekday=1, start=time(9), end=time(12))
    TimeEntry.objects.create(contract=c, date=date(2026, 12, 8), start=time(14), end=time(15))
    assert prefill_week(YEAR, WEEK) == 1  # Monday only; Tuesday already has an entry
    assert prefill_week(YEAR, WEEK) == 0  # idempotent
    assert TimeEntry.objects.filter(date=MONDAY).count() == 1


@pytest.mark.django_db
def test_prefill_respects_contract_period(student, make_contract):
    c = make_contract(student, start=date(2026, 12, 9))
    TemplateBlock.objects.create(contract=c, weekday=0, start=time(9), end=time(12))
    TemplateBlock.objects.create(contract=c, weekday=2, start=time(9), end=time(12))
    assert prefill_week(YEAR, WEEK) == 1
    assert TimeEntry.objects.get().date == date(2026, 12, 9)


def template_payload(contract_rows):
    """POST data for the templates page: {contract: [row dicts]} (all contracts on the page)."""
    data = {}
    for contract, rows in contract_rows.items():
        initial = [r for r in rows if "id" in r]
        data.update(rows_payload(rows, initial=len(initial), prefix=f"tpl{contract.pk}"))
    return data


def tpl_row(weekday, start, end, ps="", pe="", **extra):
    return {"weekday": str(weekday), "start": start, "end": end, "pause_start": ps, "pause_end": pe, **extra}


@pytest.mark.django_db
def test_template_conflicts_with_other_contract(client, student, make_contract):
    c1 = make_contract(student, end=date(2099, 12, 31))
    c2 = make_contract(student, end=date(2099, 12, 31), description="Second")
    b1 = TemplateBlock.objects.create(contract=c1, weekday=0, start=time(8), end=time(14))
    client.force_login(student)
    existing = tpl_row(0, "08:00", "14:00", id=str(b1.pk))
    # together > 10 h on Monday -> rejected, nothing saved
    resp = client.post("/templates/", template_payload({c1: [existing], c2: [tpl_row(0, "14:30", "19:30")]}))
    assert resp.status_code == 200
    assert not c2.template_blocks.exists()
    # changing both at once is checked with the new values: shorten c1, then c2 fits
    data = template_payload({c1: [tpl_row(0, "08:00", "12:00", id=str(b1.pk))], c2: [tpl_row(0, "14:30", "19:30")]})
    assert client.post("/templates/", data).status_code == 302
    b1.refresh_from_db()
    assert b1.end == time(12) and c2.template_blocks.count() == 1


@pytest.mark.django_db
def test_template_accepts_short_time_formats(client, student, make_contract):
    c = make_contract(student, end=date(2099, 12, 31))
    client.force_login(student)
    resp = client.post("/templates/", template_payload({c: [tpl_row(2, "9:00", "12:30")]}))
    assert resp.status_code == 302
    assert c.template_blocks.get().start == time(9)


@pytest.mark.django_db
def test_week_page_renders(client, student, make_contract):
    c = make_contract(student, end=date(2099, 12, 31))
    make_contract(student, description="Second")
    TemplateBlock.objects.create(contract=c, weekday=0, start=time(9), end=time(12))
    client.force_login(student)
    for url in ["/templates/", "/account/"]:
        assert client.get(url).status_code == 200, url
    assert client.get(f"/week/{YEAR}/{WEEK}/").status_code == 200
    assert client.get("/dashboard/").status_code == 200
    assert client.get("/week/2026/60/").status_code == 404


@pytest.mark.django_db
def test_fill_from_template_button(client, student, admin_user, make_contract):
    c = make_contract(student)
    TemplateBlock.objects.create(contract=c, weekday=0, start=time(9), end=time(12))
    other = make_contract(admin_user.__class__.objects.create_user(email="o@example.org", password="x"))
    TemplateBlock.objects.create(contract=other, weekday=0, start=time(9), end=time(12))
    client.force_login(student)
    url = f"/week/{YEAR}/{WEEK}/"
    assert "Fill from template" in client.get(url).content.decode()

    resp = client.post(url + "prefill/")
    assert resp.status_code == 302
    assert TimeEntry.objects.get(contract=c).date == MONDAY
    assert not TimeEntry.objects.filter(contract=other).exists()  # only the own contracts
    assert "Fill from template" not in client.get(url).content.decode()
    # the Friday job later does not fill it again
    assert prefill_week(YEAR, WEEK) == 1  # only the other user's contract
    assert TimeEntry.objects.filter(contract=c).count() == 1


@pytest.mark.django_db
def test_fill_from_template_hidden_without_template_or_when_locked(client, student, admin_user, make_contract):
    c = make_contract(student)
    client.force_login(student)
    url = f"/week/{YEAR}/{WEEK}/"
    assert "Fill from template" not in client.get(url).content.decode()  # no template
    TemplateBlock.objects.create(contract=c, weekday=0, start=time(9), end=time(12))
    export_week(c, YEAR, WEEK, by=admin_user)
    assert "Fill from template" not in client.get(url).content.decode()  # locked
    client.post(url + "prefill/")
    assert not TimeEntry.objects.exists()
