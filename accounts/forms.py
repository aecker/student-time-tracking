from django import forms
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm
from django.utils.translation import gettext_lazy as _

from .models import User


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label=_("Email"), widget=forms.EmailInput(attrs={"autofocus": True}))


def _check_matriculation_unique(value, exclude_pk=None):
    value = (value or "").strip()
    if not value:
        return value
    qs = User.objects.filter(matriculation_number=value)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise forms.ValidationError(_("This matriculation number is already in use."))
    return value


class SetupForm(SetPasswordForm):
    """First login: set a new password and, for students, the matriculation number."""

    matriculation_number = forms.CharField(label=_("Matriculation number"), max_length=20)
    field_order = ["matriculation_number", "new_password1", "new_password2"]

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        if user.is_admin:
            del self.fields["matriculation_number"]
        elif user.matriculation_number:
            self.fields["matriculation_number"].initial = user.matriculation_number

    def clean_matriculation_number(self):
        return _check_matriculation_unique(
            self.cleaned_data["matriculation_number"], exclude_pk=self.user.pk
        )

    def clean_new_password1(self):
        from django.conf import settings

        password = self.cleaned_data["new_password1"]
        if password == settings.INITIAL_PASSWORD:
            raise forms.ValidationError(_("Please choose a password different from the initial one."))
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        if "matriculation_number" in self.cleaned_data:
            user.matriculation_number = self.cleaned_data["matriculation_number"]
        user.must_complete_setup = False
        if commit:
            user.save()
        return user


class MatriculationForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["matriculation_number"]

    def clean_matriculation_number(self):
        value = _check_matriculation_unique(
            self.cleaned_data["matriculation_number"], exclude_pk=self.instance.pk
        )
        if not value:
            raise forms.ValidationError(_("This field is required."))
        return value


class AdminUserCreateForm(forms.ModelForm):
    ROLE_STUDENT = "student"
    ROLE_ADMIN = "admin"
    role = forms.ChoiceField(
        label=_("Role"),
        choices=[(ROLE_STUDENT, _("Student helper")), (ROLE_ADMIN, _("Admin"))],
        initial=ROLE_STUDENT,
    )

    class Meta:
        model = User
        fields = ["email", "last_name", "first_name"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_("A user with this email already exists."))
        return email


class AdminUserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["email", "last_name", "first_name", "matriculation_number"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.is_admin:
            del self.fields["matriculation_number"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(_("A user with this email already exists."))
        return email

    def clean_matriculation_number(self):
        return _check_matriculation_unique(
            self.cleaned_data.get("matriculation_number"), exclude_pk=self.instance.pk
        ) or None
