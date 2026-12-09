from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from contracts.models import Contract

from .rules import Block


class TimeBlock(models.Model):
    """Start and end of work with an optional pause in between."""

    start = models.TimeField(_("start"))
    pause_start = models.TimeField(_("pause start"), null=True, blank=True)
    pause_end = models.TimeField(_("pause end"), null=True, blank=True)
    end = models.TimeField(_("end"))

    class Meta:
        abstract = True

    def as_block(self, ref=None):
        return Block(self.start, self.end, self.pause_start, self.pause_end, ref=ref)

    @property
    def pause_minutes(self):
        return self.as_block().pause_minutes

    def compute_duration(self):
        return self.as_block().net_minutes


class TimeEntry(TimeBlock):
    contract = models.ForeignKey(
        Contract, on_delete=models.CASCADE, related_name="entries", verbose_name=_("contract")
    )
    date = models.DateField(_("date"))
    comment = models.CharField(_("comment"), max_length=500, blank=True)
    is_sick = models.BooleanField(_("sick"), default=False)
    duration_minutes = models.PositiveIntegerField(default=0, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["date", "start"]
        indexes = [models.Index(fields=["contract", "date"])]
        verbose_name = _("time entry")
        verbose_name_plural = _("time entries")

    def save(self, *args, **kwargs):
        self.duration_minutes = self.compute_duration()
        super().save(*args, **kwargs)

    @property
    def iso_week(self):
        return self.date.isocalendar()[:2]


class TemplateBlock(TimeBlock):
    WEEKDAYS = [
        (0, _("Monday")),
        (1, _("Tuesday")),
        (2, _("Wednesday")),
        (3, _("Thursday")),
        (4, _("Friday")),
    ]
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="template_blocks")
    weekday = models.PositiveSmallIntegerField(_("weekday"), choices=WEEKDAYS)

    class Meta:
        ordering = ["weekday", "start"]


class WeekPrefill(models.Model):
    """Marks that a contract's template was already applied to an ISO week."""

    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="prefills")
    iso_year = models.PositiveSmallIntegerField()
    iso_week = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["contract", "iso_year", "iso_week"], name="unique_prefill_per_week"
            )
        ]
