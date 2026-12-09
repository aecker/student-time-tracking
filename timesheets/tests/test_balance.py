from datetime import date, time

import pytest

from timesheets.balance import contract_balance
from timesheets.models import TimeEntry


@pytest.mark.django_db
def test_running_balance_completed_months_only(student, make_contract):
    c = make_contract(student, date(2026, 1, 1), date(2026, 6, 30), hours=10)
    # January: 12h worked (+2h), February: 7h (-3h), March (current): 1h
    TimeEntry.objects.create(contract=c, date=date(2026, 1, 5), start=time(8), end=time(14))
    TimeEntry.objects.create(contract=c, date=date(2026, 1, 6), start=time(8), end=time(14))
    TimeEntry.objects.create(contract=c, date=date(2026, 2, 2), start=time(8), end=time(14), pause_start=time(10), pause_end=time(10, 30))
    TimeEntry.objects.create(contract=c, date=date(2026, 2, 3), start=time(8), end=time(9, 30))
    TimeEntry.objects.create(contract=c, date=date(2026, 3, 2), start=time(8), end=time(9), is_sick=True)
    result = contract_balance(c, date(2026, 3, 10))
    assert [m.month for m in result.months] == [1, 2, 3]
    assert result.balance_minutes == (12 * 60 - 600) + (7 * 60 - 600)
    assert result.current.month == 3 and result.current.worked_minutes == 60
    assert result.current.target_minutes == 600


@pytest.mark.django_db
def test_partial_first_month_target(student, make_contract):
    c = make_contract(student, date(2026, 1, 17), date(2026, 3, 31), hours=31)
    result = contract_balance(c, date(2026, 2, 5))
    assert result.months[0].target_minutes == 15 * 60  # 15/31 of 31h
    assert result.months[0].completed and not result.months[1].completed
