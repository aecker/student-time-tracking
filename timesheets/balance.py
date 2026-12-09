"""Monthly targets and running balance per contract.

The balance adds up (worked - target) over completed months only. A month is
completed once its last day (or the contract's end, if earlier) has passed.
The current month is reported separately.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import ExtractMonth, ExtractYear

from contracts.calc import iter_months, month_bounds, monthly_target_hours


@dataclass
class MonthRow:
    year: int
    month: int
    target_minutes: Decimal
    worked_minutes: int
    completed: bool

    @property
    def diff_minutes(self) -> Decimal:
        return Decimal(self.worked_minutes) - self.target_minutes

    @property
    def first_day(self):
        return date(self.year, self.month, 1)


@dataclass
class ContractBalance:
    months: list = field(default_factory=list)  # MonthRows up to and including the current month
    current: MonthRow | None = None

    @property
    def completed(self):
        return [m for m in self.months if m.completed]

    @property
    def balance_minutes(self) -> Decimal:
        return sum((m.diff_minutes for m in self.completed), Decimal(0))

    @property
    def worked_minutes(self) -> int:
        return sum(m.worked_minutes for m in self.months)


def worked_by_month(contract) -> dict:
    rows = (
        contract.entries.annotate(y=ExtractYear("date"), m=ExtractMonth("date"))
        .values("y", "m")
        .annotate(total=Sum("duration_minutes"))
    )
    return {(r["y"], r["m"]): r["total"] or 0 for r in rows}


def contract_balance(contract, today: date) -> ContractBalance:
    worked = worked_by_month(contract)
    result = ContractBalance()
    for year, month in iter_months(contract.start_date, contract.end_date):
        first, last = month_bounds(year, month)
        if first > today:
            break
        completed = min(last, contract.end_date) < today
        row = MonthRow(
            year=year,
            month=month,
            target_minutes=monthly_target_hours(contract, year, month) * 60,
            worked_minutes=worked.get((year, month), 0),
            completed=completed,
        )
        result.months.append(row)
        if not completed:
            result.current = row
    return result
