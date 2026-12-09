from django.db import models
from django.utils.translation import gettext_lazy as _


class AppSettings(models.Model):
    """Global settings (a single row)."""

    auto_delete_enabled = models.BooleanField(_("automatic deletion enabled"), default=True)

    @classmethod
    def load(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj
