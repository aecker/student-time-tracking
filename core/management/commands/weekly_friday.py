from datetime import timedelta

from accounts.models import User
from core.emails import send_weekly_reminder
from exports.service import week_days
from timesheets.prefill import prefill_week

from ._base import DatedCommand


class Command(DatedCommand):
    help = "Friday 16:00: remind users to check this week and pre-fill next week's entries."

    def handle(self, *args, **options):
        today = self.get_today(options)
        year, week = today.isocalendar()[:2]
        days = week_days(year, week)

        next_year, next_week = (days[0] + timedelta(weeks=1)).isocalendar()[:2]
        created = prefill_week(next_year, next_week)
        self.stdout.write(f"Pre-filled {created} entries for week {next_week}/{next_year}.")

        users = User.objects.filter(
            is_admin=False,
            is_active=True,
            contracts__start_date__lte=days[-1],
            contracts__end_date__gte=days[0],
        ).distinct()
        sent = 0
        for user in users:
            send_weekly_reminder(user, year, week)
            sent += 1
        self.stdout.write(f"Sent {sent} reminders for week {week}/{year}.")
