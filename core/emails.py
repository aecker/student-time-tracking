from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _


def send_weekly_reminder(user, iso_year, iso_week):
    with translation.override(user.language):
        url = settings.SITE_URL + reverse("week", args=[iso_year, iso_week])
        subject = _("Please check your timesheet for week %(week)d") % {"week": iso_week}
        body = _(
            "Hello %(name)s,\n\n"
            "please check and complete your working hours for calendar week %(week)d/%(year)d:\n"
            "%(url)s\n\n"
            "Your entries for next week have been pre-filled from your weekly template.\n"
        ) % {"name": user.first_name, "week": iso_week, "year": iso_year, "url": url}
    send_mail(subject, body, None, [user.email])


def send_deletion_notice(admins, pairs):
    """Tell admins which users will be deleted, as (user, deletion_date) pairs."""
    for admin in admins:
        with translation.override(admin.language):
            lines = "\n".join(f"- {u.full_name} <{u.email}>: {d:%d.%m.%Y}" for u, d in pairs)
            subject = _("Upcoming automatic deletion of user data")
            body = _(
                "The following users and all their data will be deleted automatically:\n\n"
                "%(lines)s\n\n"
                "Automatic deletion can be turned off in the settings: %(url)s\n"
            ) % {"lines": lines, "url": settings.SITE_URL + reverse("admin_settings")}
        send_mail(subject, body, None, [admin.email])
