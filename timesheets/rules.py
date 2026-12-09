"""Working-time constraints, independent of the database.

Rules (checked per day across all of a user's contracts):
- no work on weekends
- all times between 08:00 and 20:00
- within a block: start < pause start < pause end < end
- blocks must not overlap
- at most 10 h net working time per day
- breaks (German working-time law, ArbZG §4): more than 6 h of work need at
  least 30 min of break, more than 9 h need 45 min. Pauses inside blocks and
  gaps between blocks count, but only periods of at least 15 min. No stretch
  of work longer than 6 h without such a break.
"""

from dataclasses import dataclass, field
from datetime import date, time
from typing import Any

from django.utils.translation import gettext as _

DAY_START = time(8, 0)
DAY_END = time(20, 0)
MAX_DAILY_MINUTES = 10 * 60
MIN_BREAK_SEGMENT = 15
MAX_STRETCH_MINUTES = 6 * 60
BREAK_RULES = [(9 * 60, 45), (6 * 60, 30)]  # (worked more than, required break)


def to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def fmt_minutes(minutes: int) -> str:
    return f"{minutes // 60}:{minutes % 60:02d}"


@dataclass
class Block:
    start: time
    end: time
    pause_start: time | None = None
    pause_end: time | None = None
    ref: Any = None  # identifies the form row / entry the block came from

    @property
    def has_pause(self):
        return self.pause_start is not None and self.pause_end is not None

    @property
    def pause_minutes(self) -> int:
        if not self.has_pause:
            return 0
        return max(0, to_minutes(self.pause_end) - to_minutes(self.pause_start))

    @property
    def net_minutes(self) -> int:
        return max(0, to_minutes(self.end) - to_minutes(self.start) - self.pause_minutes)

    def work_intervals(self):
        s, e = to_minutes(self.start), to_minutes(self.end)
        if self.has_pause:
            return [(s, to_minutes(self.pause_start)), (to_minutes(self.pause_end), e)]
        return [(s, e)]


@dataclass
class DayResult:
    block_errors: dict = field(default_factory=dict)  # ref -> [messages]
    day_errors: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.block_errors and not self.day_errors

    def add_block_error(self, ref, message):
        self.block_errors.setdefault(ref, []).append(message)


def validate_block(block: Block) -> list[str]:
    errors = []
    if (block.pause_start is None) != (block.pause_end is None):
        errors.append(_("Please enter both pause start and pause end, or neither."))
    if block.start < DAY_START or block.end > DAY_END:
        errors.append(_("Working hours must be between 08:00 and 20:00."))
    if block.end <= block.start:
        errors.append(_("The end must be after the start."))
    elif block.has_pause and not (block.start < block.pause_start < block.pause_end < block.end):
        errors.append(_("The pause must lie between start and end, and end after it starts."))
    return errors


def validate_blocks(blocks: list[Block]) -> DayResult:
    """Validate all blocks of one day (without the weekday check)."""
    result = DayResult()
    for block in blocks:
        for message in validate_block(block):
            result.add_block_error(block.ref, message)
    if result.block_errors:
        return result

    ordered = sorted(blocks, key=lambda b: b.start)
    for prev, nxt in zip(ordered, ordered[1:]):
        if nxt.start < prev.end:
            result.add_block_error(nxt.ref, _("This block overlaps with another block on the same day."))
    if result.block_errors:
        return result

    intervals = sorted(iv for b in blocks for iv in b.work_intervals())
    worked = sum(e - s for s, e in intervals)
    if worked > MAX_DAILY_MINUTES:
        result.day_errors.append(
            _("At most 10 hours of work per day are allowed (entered: %(total)s).")
            % {"total": fmt_minutes(worked)}
        )

    counted_break = 0
    stretch = 0
    longest_stretch = 0
    for i, (s, e) in enumerate(intervals):
        if i > 0:
            gap = s - intervals[i - 1][1]
            if gap >= MIN_BREAK_SEGMENT:
                counted_break += gap
                stretch = 0
        stretch += e - s
        longest_stretch = max(longest_stretch, stretch)

    for threshold, required in BREAK_RULES:
        if worked > threshold:
            if counted_break < required:
                result.day_errors.append(
                    _(
                        "With more than %(hours)d hours of work, at least %(required)d minutes of "
                        "break are required (breaks of at least 15 minutes count; entered: "
                        "%(entered)d minutes)."
                    )
                    % {"hours": threshold // 60, "required": required, "entered": counted_break}
                )
            break
    if longest_stretch > MAX_STRETCH_MINUTES:
        result.day_errors.append(
            _("You may not work more than 6 hours in a row without a break of at least 15 minutes.")
        )
    return result


def validate_day(day: date, blocks: list[Block]) -> DayResult:
    if day.weekday() >= 5 and blocks:
        result = DayResult()
        result.day_errors.append(_("No work is allowed on weekends."))
        return result
    return validate_blocks(blocks)
