from datetime import timedelta

from accounts.models import User
from core.emails import send_deletion_notice
from core.models import AppSettings
from core.retention import NOTICE_DAYS, due_for_deletion, users_with_deletion_date

from ._base import DatedCommand


class Command(DatedCommand):
    help = "Daily: delete users 2 years after their last contract (unless disabled)."

    def handle(self, *args, **options):
        today = self.get_today(options)
        if not AppSettings.load().auto_delete_enabled:
            self.stdout.write("Automatic deletion is disabled. Nothing done.")
            return

        notice_day = today + timedelta(days=NOTICE_DAYS)
        upcoming = [(u, d) for u, d in users_with_deletion_date() if d == notice_day]
        if upcoming:
            admins = User.objects.filter(is_admin=True, is_active=True)
            send_deletion_notice(admins, upcoming)
            self.stdout.write(f"Notified admins about {len(upcoming)} upcoming deletions.")

        for user, deletion_date in due_for_deletion(today):
            label = f"{user.full_name} <{user.email}>"
            user.delete()  # cascades to contracts, entries, templates and exports (+ PDF files)
            self.stdout.write(f"Deleted {label} (due {deletion_date:%Y-%m-%d}).")
