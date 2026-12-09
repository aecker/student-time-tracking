"""Create a week's entries from the users' weekly templates."""

import logging
from collections import defaultdict

from django.db import IntegrityError, transaction

from exports.service import contracts_in_week, locked_contract_ids, week_days

from .models import TemplateBlock, TimeEntry, WeekPrefill
from .rules import validate_day

logger = logging.getLogger(__name__)


def prefill_week(iso_year: int, iso_week: int, user=None) -> int:
    """Apply templates to the given ISO week. Returns the number of entries created.

    With `user`, only that user's contracts are filled (the "fill from template"
    button on the week page); otherwise everyone's (the Friday job).

    Runs at most once per contract and week (guarded by WeekPrefill). Only days
    within the contract are filled, and days where the user already has entries
    (from before this run) are skipped.
    """
    days = week_days(iso_year, iso_week)
    contracts = contracts_in_week(iso_year, iso_week)
    if user is not None:
        contracts = contracts.filter(user=user)
    contracts = list(contracts.prefetch_related("template_blocks"))
    locked = locked_contract_ids([c.pk for c in contracts], iso_year, iso_week)

    by_user = defaultdict(list)
    for contract in contracts:
        by_user[contract.user_id].append(contract)

    created = 0
    for user_id, user_contracts in by_user.items():
        busy_days = set(
            TimeEntry.objects.filter(contract__user_id=user_id, date__in=days).values_list(
                "date", flat=True
            )
        )
        new_by_day = defaultdict(list)
        for contract in user_contracts:
            if contract.pk in locked:
                continue
            try:
                with transaction.atomic():
                    WeekPrefill.objects.create(contract=contract, iso_year=iso_year, iso_week=iso_week)
            except IntegrityError:
                continue  # already done for this week
            for block in contract.template_blocks.all():
                day = days[block.weekday]
                if day in busy_days or not contract.is_active_on(day):
                    continue
                new_by_day[day].append(
                    TimeEntry(
                        contract=contract,
                        date=day,
                        start=block.start,
                        pause_start=block.pause_start,
                        pause_end=block.pause_end,
                        end=block.end,
                    )
                )
        for day, entries in new_by_day.items():
            result = validate_day(day, [e.as_block() for e in entries])
            if not result.ok:
                logger.warning("Skipping prefill for user %s on %s: %s", user_id, day, result)
                continue
            for entry in entries:
                entry.save()
                created += 1
    return created


def prefill_pending(contracts, iso_year: int, iso_week: int, locked_ids) -> bool:
    """True if one of these contracts has a template and this week has not been
    pre-filled for it yet (and is not locked)."""
    done = set(
        WeekPrefill.objects.filter(
            contract__in=contracts, iso_year=iso_year, iso_week=iso_week
        ).values_list("contract_id", flat=True)
    )
    candidates = [c.pk for c in contracts if c.pk not in done and c.pk not in locked_ids]
    return TemplateBlock.objects.filter(contract_id__in=candidates).exists()
