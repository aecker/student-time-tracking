from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from contracts.models import Contract


def export_path(instance, filename):
    return f"timesheets/{instance.iso_year}/{filename}"


class TimesheetExport(models.Model):
    """One stored PDF version of a contract's weekly timesheet.

    The existence of any export for (contract, week) locks that week's entries
    for the student.
    """

    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="exports")
    iso_year = models.PositiveSmallIntegerField()
    iso_week = models.PositiveSmallIntegerField()
    version = models.PositiveIntegerField()
    file = models.FileField(upload_to=export_path)
    created_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-iso_year", "-iso_week", "contract", "-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["contract", "iso_year", "iso_week", "version"],
                name="unique_export_version",
            )
        ]

    def __str__(self):
        return f"{self.contract} KW{self.iso_week}/{self.iso_year} v{self.version}"


@receiver(post_delete, sender=TimesheetExport)
def delete_export_file(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)
