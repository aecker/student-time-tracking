from datetime import date

import pytest

from accounts.models import User
from contracts.models import Contract, SalaryCategory


@pytest.fixture(autouse=True)
def _media_and_language(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.LANGUAGE_CODE = "en"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"


@pytest.fixture
def category(db):
    return SalaryCategory.objects.create(name="SHK", hourly_rate="14.00")


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser("admin@example.org", "admin-pass-123", first_name="Ada", last_name="Admin", language="en")


@pytest.fixture
def student(db):
    return User.objects.create_user(
        "student@example.org",
        "student-pass-123",
        first_name="Sam",
        last_name="Student",
        matriculation_number="111",
        must_complete_setup=False,
        language="en",
    )


@pytest.fixture
def make_contract(category):
    def make(user, start=date(2026, 1, 1), end=date(2026, 12, 31), hours=40, **kw):
        defaults = dict(description="Tutor", cost_center="CC1", supervisor="Dr. X", salary_category=category)
        defaults.update(kw)
        return Contract.objects.create(
            user=user, start_date=start, end_date=end, hours_per_month=hours, **defaults
        )

    return make
