from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from . import calc


class SalaryCategory(models.Model):
    name = models.CharField(_("name"), max_length=100, unique=True)
    hourly_rate = models.DecimalField(_("hourly rate (€)"), max_digits=6, decimal_places=2)

    class Meta:
        ordering = ["name"]
        verbose_name = _("salary category")
        verbose_name_plural = _("salary categories")

    def __str__(self):
        return f"{self.name} ({self.hourly_rate} €/h)"


class ContractQuerySet(models.QuerySet):
    def active_between(self, first, last):
        """Contracts overlapping the date range [first, last]."""
        return self.filter(start_date__lte=last, end_date__gte=first)

    def active_on(self, day):
        return self.active_between(day, day)


class Contract(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="contracts",
        verbose_name=_("user"),
    )
    start_date = models.DateField(_("start date"))
    end_date = models.DateField(_("end date"))
    hours_per_month = models.DecimalField(_("hours per month"), max_digits=5, decimal_places=2)
    description = models.CharField(_("course / job description"), max_length=255)
    cost_center = models.CharField(_("cost center"), max_length=100)
    supervisor = models.CharField(_("supervisor"), max_length=150)
    salary_category = models.ForeignKey(
        SalaryCategory, on_delete=models.PROTECT, verbose_name=_("salary category")
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ContractQuerySet.as_manager()

    class Meta:
        ordering = ["start_date", "pk"]
        verbose_name = _("contract")
        verbose_name_plural = _("contracts")

    def __str__(self):
        return f"{self.description} ({self.start_date:%d.%m.%Y}–{self.end_date:%d.%m.%Y})"

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": _("The end date must not be before the start date.")})

    def is_active_on(self, day):
        return self.start_date <= day <= self.end_date

    @property
    def months_total(self):
        return calc.months_total(self.start_date, self.end_date)

    @property
    def hours_total(self):
        return self.hours_per_month * self.months_total
