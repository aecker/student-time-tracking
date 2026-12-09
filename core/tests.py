from datetime import date, time

import pytest
from django.core import mail
from django.core.management import call_command

from accounts.models import User
from core.models import AppSettings
from timesheets.models import TemplateBlock, TimeEntry


@pytest.mark.django_db
def test_purge_after_two_years(student, admin_user, make_contract):
    make_contract(student, date(2024, 1, 1), date(2024, 6, 30))
    call_command("purge_expired", today="2026-06-30")
    assert User.objects.filter(pk=student.pk).exists()  # exactly 2 years: not yet
    call_command("purge_expired", today="2026-07-01")
    assert not User.objects.filter(pk=student.pk).exists()


@pytest.mark.django_db
def test_purge_respects_switch(student, make_contract):
    make_contract(student, date(2020, 1, 1), date(2020, 6, 30))
    settings_obj = AppSettings.load()
    settings_obj.auto_delete_enabled = False
    settings_obj.save()
    call_command("purge_expired", today="2026-07-01")
    assert User.objects.filter(pk=student.pk).exists()


@pytest.mark.django_db
def test_deletion_notice_one_week_before(student, admin_user, make_contract):
    make_contract(student, date(2024, 1, 1), date(2024, 6, 30))
    call_command("purge_expired", today="2026-06-24")
    assert len(mail.outbox) == 1 and student.email in mail.outbox[0].body


@pytest.mark.django_db
def test_weekly_friday(student, make_contract):
    c = make_contract(student)
    TemplateBlock.objects.create(contract=c, weekday=0, start=time(9), end=time(12))
    call_command("weekly_friday", today="2026-12-04")  # Friday of week 49
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [student.email]
    assert TimeEntry.objects.get().date == date(2026, 12, 7)
