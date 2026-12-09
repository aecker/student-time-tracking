from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, username):
        return self.get(email__iexact=username)

    def _create(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_admin", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        """Used by `manage.py createsuperuser` to create the first admin."""
        extra.update(is_admin=True, is_superuser=True, must_complete_setup=False)
        return self._create(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """A person who can log in: either an admin or a student helper.

    Admins never have contracts. Login identity is the email address, which
    keeps the model compatible with a later SSO backend matching by email.
    """

    email = models.EmailField(_("email"), unique=True)
    first_name = models.CharField(_("first name"), max_length=150)
    last_name = models.CharField(_("last name"), max_length=150)
    matriculation_number = models.CharField(
        _("matriculation number"), max_length=20, unique=True, null=True, blank=True
    )
    is_admin = models.BooleanField(_("admin"), default=False)
    is_active = models.BooleanField(_("active"), default=True)
    must_complete_setup = models.BooleanField(default=True)
    language = models.CharField(
        _("language"), max_length=5, choices=settings.LANGUAGES, default=settings.LANGUAGE_CODE
    )
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = _("user")
        verbose_name_plural = _("users")

    def __str__(self):
        return self.full_name or self.email

    @property
    def full_name(self):
        return f"{self.last_name}, {self.first_name}".strip(", ")

    @property
    def is_staff(self):
        return self.is_admin

    def save(self, *args, **kwargs):
        self.email = self.email.lower()
        if not self.matriculation_number:
            self.matriculation_number = None
        super().save(*args, **kwargs)
