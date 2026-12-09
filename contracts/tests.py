from datetime import date
from decimal import Decimal

import pytest

from contracts.calc import month_fraction, months_total


def test_full_months():
    assert months_total(date(2026, 1, 1), date(2026, 3, 31)) == 3


def test_partial_month_pro_rata_by_calendar_days():
    assert months_total(date(2026, 1, 1), date(2026, 3, 15)) == 2 + Decimal(15) / 31
    assert month_fraction(date(2026, 2, 15), date(2026, 5, 1), 2026, 2) == Decimal(14) / 28


@pytest.mark.django_db
def test_hours_total(student, make_contract):
    c = make_contract(student, date(2026, 1, 1), date(2026, 3, 15), hours=31)
    assert c.hours_total == Decimal(31) * (2 + Decimal(15) / 31)


@pytest.mark.django_db
def test_start_date_locked_after_entries(client, admin_user, student, make_contract):
    from datetime import time

    from timesheets.models import TimeEntry

    c = make_contract(student)
    TimeEntry.objects.create(contract=c, date=date(2026, 3, 2), start=time(9), end=time(12))
    client.force_login(admin_user)
    data = {
        "start_date": "2025-12-01", "end_date": "2026-02-28", "hours_per_month": "40",
        "description": "Tutor", "cost_center": "CC1", "supervisor": "X",
        "salary_category": c.salary_category_id,
    }
    response = client.post(f"/manage/contracts/{c.pk}/edit/", data)
    assert response.status_code == 200  # end date before existing entry -> error
    c.refresh_from_db()
    assert c.start_date == date(2026, 1, 1)
    data["end_date"] = "2026-06-30"
    response = client.post(f"/manage/contracts/{c.pk}/edit/", data)
    assert response.status_code == 302
    c.refresh_from_db()
    assert c.start_date == date(2026, 1, 1)  # disabled field ignored
    assert c.end_date == date(2026, 6, 30)


@pytest.mark.django_db
def test_weekly_average(student, make_contract):
    from contracts.calc import weekly_average_minutes

    # 40 h/month for 6 months = 240 h over 182 days (26 weeks) = 9:13.8 -> 9:15
    c = make_contract(student, date(2026, 10, 1), date(2027, 3, 31), hours=40)
    assert weekly_average_minutes(c) == 555
