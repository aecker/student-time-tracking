"""Data retention: users are deleted 2 years after their last contract ended."""

from datetime import date, timedelta

from django.db.models import Max

from accounts.models import User

RETENTION_YEARS = 2
NOTICE_DAYS = 7


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def users_with_deletion_date():
    """Yield (user, deletion_date) for all students with at least one contract."""
    users = User.objects.filter(is_admin=False).annotate(last_end=Max("contracts__end_date"))
    for user in users.filter(last_end__isnull=False):
        # Deleted on the day after the 2 years have passed.
        yield user, add_years(user.last_end, RETENTION_YEARS) + timedelta(days=1)


def due_for_deletion(today: date):
    return [(u, d) for u, d in users_with_deletion_date() if d <= today]


def upcoming_deletions(today: date, days: int = NOTICE_DAYS):
    """Users to be deleted within the next `days` days (and overdue ones)."""
    limit = today + timedelta(days=days)
    return sorted(
        [(u, d) for u, d in users_with_deletion_date() if d <= limit], key=lambda pair: pair[1]
    )
