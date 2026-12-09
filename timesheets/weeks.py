from datetime import timedelta

from django.http import Http404

from exports.service import week_days


def parse_week(year: int, week: int):
    """Monday–Friday of the ISO week, or 404 for an invalid week."""
    try:
        return week_days(year, week)
    except ValueError:
        raise Http404("Invalid calendar week")


def shift_week(year: int, week: int, delta: int):
    monday = week_days(year, week)[0] + timedelta(weeks=delta)
    y, w, _ = monday.isocalendar()
    return y, w
