"""Create demo data for local testing. Never run this on the production server."""

from datetime import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from contracts.models import Contract, SalaryCategory
from timesheets.models import TemplateBlock

ADMIN_EMAIL = "admin@example.org"
ADMIN_PASSWORD = "demo-admin-password"
STUDENT_EMAIL = "student@example.org"
STUDENT_PASSWORD = "demo-student-password"


class Command(BaseCommand):
    help = "Create a demo admin, salary categories, and a student with two contracts."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            self.stderr.write("Refusing to seed demo data with DEBUG=False.")
            return
        admin, created = User.objects.get_or_create(
            email=ADMIN_EMAIL,
            defaults={"first_name": "Ada", "last_name": "Admin", "is_admin": True, "must_complete_setup": False},
        )
        if created:
            admin.set_password(ADMIN_PASSWORD)
            admin.save()
        shk, _ = SalaryCategory.objects.get_or_create(name="SHK", defaults={"hourly_rate": "14.25"})
        whk, _ = SalaryCategory.objects.get_or_create(name="WHK", defaults={"hourly_rate": "16.50"})
        student, created = User.objects.get_or_create(
            email=STUDENT_EMAIL,
            defaults={
                "first_name": "Sam",
                "last_name": "Student",
                "matriculation_number": "21234567",
                "must_complete_setup": False,
            },
        )
        if created:
            student.set_password(STUDENT_PASSWORD)
            student.save()
            year = timezone.localdate().year
            c1 = Contract.objects.create(
                user=student,
                start_date=f"{year}-10-01",
                end_date=f"{year + 1}-03-31",
                hours_per_month=40,
                description="Tutor Machine Learning",
                cost_center="CC-1234",
                supervisor="Dr. Example",
                salary_category=shk,
            )
            Contract.objects.create(
                user=student,
                start_date=f"{year}-12-01",
                end_date=f"{year + 1}-02-28",
                hours_per_month=20,
                description="Research assistant",
                cost_center="CC-5678",
                supervisor="Prof. Example",
                salary_category=whk,
            )
            for weekday in (0, 2):
                TemplateBlock.objects.create(
                    contract=c1, weekday=weekday, start=time(9), pause_start=time(12),
                    pause_end=time(12, 30), end=time(14),
                )
        self.stdout.write(f"Admin: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        self.stdout.write(f"Student: {STUDENT_EMAIL} / {STUDENT_PASSWORD}")
