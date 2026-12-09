from collections import defaultdict
from datetime import date

from django import forms
from django.forms import BaseModelFormSet, modelformset_factory
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from contracts.models import Contract

from .models import TemplateBlock, TimeEntry
from .rules import Block, validate_blocks, validate_day


class TimeInput(forms.TimeInput):
    """Plain text field for HH:MM. Native time pickers look different in every
    browser (Safari shows a grey default time); the JS normalises '930' etc."""

    input_type = "text"

    def __init__(self, **kwargs):
        attrs = {
            "class": "form-control form-control-sm time-input",
            "placeholder": "--:--",
            "inputmode": "numeric",
            "maxlength": 5,
            "autocomplete": "off",
        }
        super().__init__(format="%H:%M", attrs=attrs, **kwargs)


TIME_FIELDS = ["start", "pause_start", "pause_end", "end"]


class _BlockFormMixin:
    def has_changed(self):
        # A new, untouched row (only its hidden date/weekday/contract set) counts as empty.
        if not self.instance.pk:
            keys = TIME_FIELDS + ["comment", "is_sick"]
            if not any(self.data.get(self.add_prefix(k)) for k in keys):
                return False
        return super().has_changed()


def _row_date(form):
    value = form["date"].value()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


class TimeEntryForm(_BlockFormMixin, forms.ModelForm):
    class Meta:
        model = TimeEntry
        fields = ["date", "contract", *TIME_FIELDS, "comment", "is_sick"]
        widgets = {
            "date": forms.HiddenInput,
            "start": TimeInput,
            "pause_start": TimeInput,
            "pause_end": TimeInput,
            "end": TimeInput,
            "comment": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
            "is_sick": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, week_contracts=(), locked_ids=frozenset(), admin_mode=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.admin_mode = admin_mode
        self.locked_ids = locked_ids
        self.week_contracts = list(week_contracts)
        field = self.fields["contract"]
        field.queryset = Contract.objects.filter(pk__in=[c.pk for c in self.week_contracts])
        field.widget.attrs["class"] = "form-select form-select-sm"
        field.empty_label = "—"
        day = _row_date(self)
        self.day = day
        if day:
            options = self.contract_options(day)
            if self.instance.pk and self.instance.contract not in options:
                options.append(self.instance.contract)
            field.choices = [(c.pk, c.description) for c in options]
            if len(options) == 1:
                field.widget = forms.HiddenInput()
                field.initial = options[0].pk
                self.single_contract = options[0]

    single_contract = None

    def contract_options(self, day):
        return [
            c
            for c in self.week_contracts
            if c.is_active_on(day) and (self.admin_mode or c.pk not in self.locked_ids)
        ]

    def clean(self):
        cleaned = super().clean()
        day, contract = cleaned.get("date"), cleaned.get("contract")
        if day and contract:
            if not contract.is_active_on(day):
                self.add_error("contract", _("The contract is not active on this day."))
            elif not self.admin_mode and contract.pk in self.locked_ids:
                self.add_error(None, _("This week has been exported and can no longer be changed."))
        return cleaned


class BaseWeekFormSet(BaseModelFormSet):
    """All editable entries of one user and week. Validates each day as a whole."""

    def __init__(self, *args, days=(), fixed_entries=(), **kwargs):
        self.days = list(days)
        self.fixed_entries = list(fixed_entries)  # locked entries that still count per day
        self.day_errors = {}
        super().__init__(*args, **kwargs)

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        by_day = defaultdict(list)
        for form in self.forms:
            if not form.has_changed() and not form.instance.pk:
                continue
            if self._should_delete_form(form):
                continue
            data = form.cleaned_data
            if data.get("date") not in self.days:
                form.add_error(None, _("Invalid date."))
                continue
            block = form.instance.__class__(
                start=data["start"],
                end=data["end"],
                pause_start=data.get("pause_start"),
                pause_end=data.get("pause_end"),
            ).as_block(ref=form)
            by_day[data["date"]].append(block)
        for entry in self.fixed_entries:
            by_day[entry.date].append(entry.as_block(ref=None))

        has_errors = False
        for day, blocks in by_day.items():
            result = validate_day(day, blocks)
            for ref, messages in result.block_errors.items():
                has_errors = True
                if ref is None:
                    self.day_errors.setdefault(day, []).extend(messages)
                else:
                    for message in messages:
                        ref.add_error(None, message)
            if result.day_errors:
                has_errors = True
                self.day_errors.setdefault(day, []).extend(result.day_errors)
        if has_errors:
            raise forms.ValidationError(gettext_lazy("Please correct the errors below."))


WeekFormSet = modelformset_factory(
    TimeEntry, form=TimeEntryForm, formset=BaseWeekFormSet, extra=0, can_delete=True
)


class TemplateBlockForm(_BlockFormMixin, forms.ModelForm):
    class Meta:
        model = TemplateBlock
        fields = ["weekday", *TIME_FIELDS]
        widgets = {
            "weekday": forms.HiddenInput,
            "start": TimeInput,
            "pause_start": TimeInput,
            "pause_end": TimeInput,
            "end": TimeInput,
        }


class BaseTemplateFormSet(BaseModelFormSet):
    """Template blocks of one contract. Each weekday is checked on its own here;
    `cross_validate_templates` then checks weekdays across contracts."""

    def __init__(self, *args, **kwargs):
        self.day_errors = {}
        self.blocks_by_day = {}
        super().__init__(*args, **kwargs)

    def clean(self):
        super().clean()
        self.blocks_by_day = {}
        if any(self.errors):
            return
        by_day = defaultdict(list)
        for form in self.forms:
            if not form.has_changed() and not form.instance.pk:
                continue
            if self._should_delete_form(form):
                continue
            data = form.cleaned_data
            if data.get("weekday") not in range(5):
                form.add_error(None, _("Invalid weekday."))
                continue
            block = TemplateBlock(
                start=data["start"],
                end=data["end"],
                pause_start=data.get("pause_start"),
                pause_end=data.get("pause_end"),
            ).as_block(ref=form)
            by_day[data["weekday"]].append(block)
        self.blocks_by_day = dict(by_day)

        has_errors = False
        for weekday, blocks in by_day.items():
            has_errors |= _apply_result(self, weekday, validate_blocks(blocks))
        if has_errors:
            raise forms.ValidationError(gettext_lazy("Please correct the errors below."))


def _apply_result(formset, weekday, result, foreign=False) -> bool:
    """Attach a validation result to the formset's forms and day errors."""
    has_errors = False
    for ref, messages in result.block_errors.items():
        has_errors = True
        if ref is None:
            formset.day_errors.setdefault(weekday, []).extend(
                _("Conflict with the template of another contract: %(msg)s") % {"msg": m}
                for m in messages
            )
        else:
            for message in messages:
                ref.add_error(None, message)
    if result.day_errors:
        has_errors = True
        messages = result.day_errors
        if foreign:
            messages = [
                _("Together with the template of another contract: %(msg)s") % {"msg": m}
                for m in messages
            ]
        formset.day_errors.setdefault(weekday, []).extend(messages)
    return has_errors


def cross_validate_templates(items) -> bool:
    """Check each weekday of each contract's template together with the templates
    of the user's other contracts that overlap in time.

    `items` is a list of (contract, formset) whose formsets are already valid.
    Returns True if everything is fine.
    """
    ok = True
    for contract, formset in items:
        others = [
            other_fs
            for other, other_fs in items
            if other.pk != contract.pk
            and other.start_date <= contract.end_date
            and other.end_date >= contract.start_date
        ]
        if not others:
            continue
        for weekday in range(5):
            own = formset.blocks_by_day.get(weekday, [])
            foreign = [
                Block(b.start, b.end, b.pause_start, b.pause_end, ref=None)
                for other_fs in others
                for b in other_fs.blocks_by_day.get(weekday, [])
            ]
            if not own or not foreign:
                continue
            if _apply_result(formset, weekday, validate_blocks(own + foreign), foreign=True):
                ok = False
    return ok


TemplateFormSet = modelformset_factory(
    TemplateBlock, form=TemplateBlockForm, formset=BaseTemplateFormSet, extra=0, can_delete=True
)
