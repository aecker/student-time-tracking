"""Create demo data for local testing and demos. Never run this on the production server.

Creates an admin, two salary categories and several student helpers with
contracts, weekly templates and generated working hours in the past. Weeks
older than two weeks are exported (and therefore locked), one of them with a
correction (version 2). The current week is left empty for trying things out.
"""

import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from contracts.models import Contract, SalaryCategory
from core.retention import add_years
from exports.service import export_week
from timesheets.models import TemplateBlock, TimeEntry
from timesheets.rules import Block, validate_day

DEMO_DOMAIN = "example.org"
ADMIN_EMAIL = f"admin@{DEMO_DOMAIN}"
ADMIN_PASSWORD = "demo-admin-password"
# All demo students who have completed their first login share this password.
STUDENT_PASSWORD = "demo-student-password"

COMMENTS = [
    "Tutorium",
    "Übungsblatt korrigiert",
    "Sprechstunde",
    "Literaturrecherche",
    "Datenanalyse",
    "Vorbereitung Übung",
    "Klausuraufsicht",
    "Code-Review",
    "",
    "",
    "",
    "",
]
START_TIMES = [time(8), time(8, 30), time(9), time(10), time(13), time(14)]


@dataclass
class ContractSpec:
    start: date
    end: date
    hours: int
    description: str
    cost_center: str
    supervisor: str
    category: str
    weekdays: tuple  # days on which hours are generated (0 = Monday)
    effort: float = 1.0  # > 1 means overtime, < 1 means minus hours


@dataclass
class StudentSpec:
    email: str
    first_name: str
    last_name: str
    matriculation: str | None
    contracts: list = field(default_factory=list)
    set_up: bool = True  # False: has not logged in yet (uses INITIAL_PASSWORD)


def demo_students(today: date):
    y = today.year
    return [
        StudentSpec(
            "student@example.org", "Sam", "Student", "21234567",
            [
                ContractSpec(date(y, 10, 1), date(y + 1, 3, 31), 40, "Tutor Machine Learning",
                             "CC-1234", "Dr. Example", "SHK", (0, 2), 0.95),
                ContractSpec(date(y, 12, 1), date(y + 1, 2, 28), 20, "Research assistant",
                             "CC-5678", "Prof. Example", "WHK", (1, 3)),
            ],
        ),
        StudentSpec(
            "lena.becker@example.org", "Lena", "Becker", "21876543",
            [
                ContractSpec(date(y, 4, 1), date(y, 9, 30), 40, "Tutorin Informatik I",
                             "CC-1234", "Dr. Example", "SHK", (0, 1, 3), 1.1),
                ContractSpec(date(y, 10, 1), date(y + 1, 3, 31), 30, "Tutorin Informatik I (Verlängerung)",
                             "CC-1234", "Dr. Example", "SHK", (1, 3), 1.05),
            ],
        ),
        StudentSpec(
            "jonas.weber@example.org", "Jonas", "Weber", "21555123",
            [
                ContractSpec(date(y, 1, 1), date(y, 12, 31), 60, "Wissenschaftliche Hilfskraft Bildanalyse",
                             "CC-9001", "Prof. Example", "WHK", (0, 1, 2, 4), 1.12),
            ],
        ),
        StudentSpec(
            "mehmet.yilmaz@example.org", "Mehmet", "Yılmaz", "21444789",
            [
                ContractSpec(date(y, 3, 15), date(y, 9, 14), 35, "Tutor Statistik",
                             "CC-2345", "Dr. Muster", "SHK", (2, 4), 0.85),
            ],
        ),
        StudentSpec(
            "paul.schmidt@example.org", "Paul", "Schmidt", "20111222",
            [
                # Ended almost 2 years ago: due for deletion in 4 days ("upcoming deletions").
                ContractSpec(date(y - 2, 6, 1), add_years(today, -2) + timedelta(days=3), 40,
                             "Tutor Programmierkurs", "CC-1234", "Dr. Example", "SHK", (0, 3)),
            ],
        ),
        StudentSpec(
            "anna.nowak@example.org", "Anna", "Nowak", None,
            [
                ContractSpec(date(y + 1, 1, 1), date(y + 1, 6, 30), 40, "Tutorin Datenbanken",
                             "CC-3456", "Dr. Muster", "SHK", (1, 3)),
            ],
            set_up=False,
        ),
    ]


def _plus(t: time, minutes: int) -> time:
    return (datetime.combine(date.min, t) + timedelta(minutes=minutes)).time()


def _round15(minutes: float) -> int:
    return max(60, int(round(minutes / 15)) * 15)


def day_block(rng: random.Random, minutes: int) -> Block:
    """One block of `minutes` net work, with a 30-minute pause above 5 hours."""
    minutes = min(minutes, 8 * 60)
    pause = 30 if minutes > 5 * 60 else 0
    latest_start = 20 * 60 - minutes - pause
    starts = [t for t in START_TIMES if t.hour * 60 + t.minute <= latest_start] or [time(8)]
    start = rng.choice(starts)
    end = _plus(start, minutes + pause)
    if pause:
        first = (minutes // 2) // 15 * 15
        ps = _plus(start, first)
        return Block(start, end, ps, _plus(ps, pause))
    return Block(start, end)


class Command(BaseCommand):
    help = "Create demo users, contracts and past working hours (DEBUG only)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help=f"Delete all @{DEMO_DOMAIN} users and their data first.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            self.stderr.write("Refusing to seed demo data with DEBUG=False.")
            return
        today = timezone.localdate()
        if options["reset"]:
            deleted = User.objects.filter(email__iendswith=f"@{DEMO_DOMAIN}")
            self.stdout.write(f"Deleting {deleted.count()} demo users and their data.")
            for user in deleted:
                user.delete()  # also removes stored PDFs

        with transaction.atomic():
            admin = self._admin()
            categories = {
                "SHK": SalaryCategory.objects.get_or_create(name="SHK", defaults={"hourly_rate": "14.25"})[0],
                "WHK": SalaryCategory.objects.get_or_create(name="WHK", defaults={"hourly_rate": "16.50"})[0],
            }
            for spec in demo_students(today):
                self._student(spec, categories, admin, today)

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"Admin:    {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        self.stdout.write(f"Students: any of the @{DEMO_DOMAIN} users below / {STUDENT_PASSWORD}")
        for user in User.objects.filter(is_admin=False, email__iendswith=f"@{DEMO_DOMAIN}"):
            note = "  (first login: use INITIAL_PASSWORD from .env)" if user.must_complete_setup else ""
            self.stdout.write(f"          {user.email}{note}")

    def _admin(self):
        admin, created = User.objects.get_or_create(
            email=ADMIN_EMAIL,
            defaults={"first_name": "Ada", "last_name": "Admin", "is_admin": True, "must_complete_setup": False},
        )
        if created:
            admin.set_password(ADMIN_PASSWORD)
            admin.save()
        return admin

    def _student(self, spec, categories, admin, today):
        user, created = User.objects.get_or_create(
            email=spec.email,
            defaults={
                "first_name": spec.first_name,
                "last_name": spec.last_name,
                "matriculation_number": spec.matriculation if spec.set_up else None,
                "must_complete_setup": not spec.set_up,
            },
        )
        if not created:
            self.stdout.write(f"Skipping {spec.email} (exists; use --reset to recreate).")
            return
        user.set_password(STUDENT_PASSWORD if spec.set_up else settings.INITIAL_PASSWORD)
        user.save()

        rng = random.Random(spec.email)
        current_monday = today - timedelta(days=today.weekday())
        busy = {}  # date -> list of Blocks across this user's contracts
        for cs in spec.contracts:
            contract = Contract.objects.create(
                user=user,
                start_date=cs.start,
                end_date=cs.end,
                hours_per_month=cs.hours,
                description=cs.description,
                cost_center=cs.cost_center,
                supervisor=cs.supervisor,
                salary_category=categories[cs.category],
            )
            weekly = cs.hours * 12 / 52 * 60
            per_day = weekly / len(cs.weekdays)

            if cs.end >= today:
                for wd in cs.weekdays:
                    block = day_block(random.Random(f"{spec.email}-{wd}"), _round15(per_day))
                    TemplateBlock.objects.create(
                        contract=contract, weekday=wd, start=block.start, end=block.end,
                        pause_start=block.pause_start, pause_end=block.pause_end,
                    )

            day = cs.start
            while day <= cs.end and day < current_monday:
                if day.weekday() in cs.weekdays and rng.random() > 0.08:  # some days off
                    self._entry(contract, day, rng, per_day * cs.effort, busy)
                day += timedelta(days=1)

            self._export_past_weeks(contract, admin, current_monday)

    def _entry(self, contract, day, rng, mean_minutes, busy):
        minutes = _round15(mean_minutes * rng.uniform(0.8, 1.2))
        block = day_block(rng, minutes)
        if not validate_day(day, busy.get(day, []) + [block]).ok:
            return
        busy.setdefault(day, []).append(block)
        sick = rng.random() < 0.03
        TimeEntry.objects.create(
            contract=contract,
            date=day,
            start=block.start,
            end=block.end,
            pause_start=block.pause_start,
            pause_end=block.pause_end,
            is_sick=sick,
            comment="krank" if sick else rng.choice(COMMENTS),
        )

    def _export_past_weeks(self, contract, admin, current_monday):
        """Export all weeks that ended more than two weeks ago."""
        cutoff = current_monday - timedelta(weeks=2)
        monday = contract.start_date - timedelta(days=contract.start_date.weekday())
        corrected = False
        while monday < cutoff and monday <= contract.end_date:
            iso_year, iso_week = monday.isocalendar()[:2]
            if contract.start_date <= monday + timedelta(days=4):
                export_week(contract, iso_year, iso_week, by=admin)
                # One admin correction per long contract, to show a version 2.
                if not corrected and (cutoff - monday).days < 60:
                    entry = contract.entries.filter(
                        date__range=(monday, monday + timedelta(days=4))
                    ).first()
                    if entry and entry.end < time(19, 45):
                        entry.end = _plus(entry.end, 15)
                        entry.comment = (entry.comment + " (korrigiert)").strip()
                        entry.save()
                        export_week(contract, iso_year, iso_week, by=admin)
                        corrected = True
            monday += timedelta(weeks=1)
