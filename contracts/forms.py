from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Contract, SalaryCategory


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class ContractForm(forms.ModelForm):
    class Meta:
        model = Contract
        fields = [
            "start_date",
            "end_date",
            "hours_per_month",
            "description",
            "cost_center",
            "supervisor",
            "salary_category",
        ]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_entries = bool(self.instance.pk) and self.instance.entries.exists()
        if self.has_entries:
            self.fields["start_date"].disabled = True
            self.fields["start_date"].help_text = _(
                "The start date cannot be changed because hours have been entered."
            )

    def clean_hours_per_month(self):
        value = self.cleaned_data["hours_per_month"]
        if value <= 0:
            raise forms.ValidationError(_("Must be greater than zero."))
        return value

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", _("The end date must not be before the start date."))
        elif self.instance.pk and start and end:
            outside = self.instance.entries.exclude(date__range=(start, end))
            if outside.exists():
                last = outside.order_by("-date").first().date
                self.add_error(
                    "end_date",
                    _("There are hours entered outside this period (latest: %(date)s).")
                    % {"date": last.strftime("%d.%m.%Y")},
                )
        return cleaned


class SalaryCategoryForm(forms.ModelForm):
    class Meta:
        model = SalaryCategory
        fields = ["name", "hourly_rate"]

    def clean_hourly_rate(self):
        value = self.cleaned_data["hourly_rate"]
        if value <= 0:
            raise forms.ValidationError(_("Must be greater than zero."))
        return value
