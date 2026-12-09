"""Contract arithmetic. Partial months count pro rata by calendar days."""

from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal


def iter_months(start: date, end: date):
    """Yield (year, month) for every month touched by [start, end]."""
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield year, month
        month += 1
        if month > 12:
            year, month = year + 1, 1


def month_bounds(year: int, month: int):
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def month_fraction(start: date, end: date, year: int, month: int) -> Decimal:
    """Share of the month (year, month) covered by [start, end], by calendar days."""
    first, last = month_bounds(year, month)
    lo, hi = max(start, first), min(end, last)
    if hi < lo:
        return Decimal(0)
    return Decimal((hi - lo).days + 1) / Decimal(last.day)


def months_total(start: date, end: date) -> Decimal:
    return sum((month_fraction(start, end, y, m) for y, m in iter_months(start, end)), Decimal(0))


def monthly_target_hours(contract, year: int, month: int) -> Decimal:
    return contract.hours_per_month * month_fraction(
        contract.start_date, contract.end_date, year, month
    )


def weekly_average_minutes(contract, round_to: int = 5) -> int:
    """Average weekly working time: hours total / number of weeks in the contract,
    in minutes, rounded to `round_to` minutes."""
    days = (contract.end_date - contract.start_date).days + 1
    minutes = contract.hours_total * 60 / (Decimal(days) / 7)
    return int((minutes / round_to).quantize(Decimal(1), rounding=ROUND_HALF_UP)) * round_to
