from datetime import date, time

from timesheets.rules import Block, validate_day

MONDAY = date(2026, 12, 7)
SATURDAY = date(2026, 12, 12)


def b(start, end, ps=None, pe=None, ref=None):
    t = lambda s: time(*map(int, s.split(":"))) if s else None  # noqa: E731
    return Block(t(start), t(end), t(ps), t(pe), ref=ref)


def test_simple_day_ok():
    assert validate_day(MONDAY, [b("09:00", "13:00")]).ok


def test_weekend_rejected():
    result = validate_day(SATURDAY, [b("09:00", "10:00")])
    assert not result.ok and result.day_errors


def test_time_window():
    assert not validate_day(MONDAY, [b("07:30", "10:00", ref=1)]).ok
    assert not validate_day(MONDAY, [b("15:00", "20:30", ref=1)]).ok
    assert validate_day(MONDAY, [b("08:00", "12:00"), b("16:00", "20:00")]).ok


def test_end_before_start_and_pause_outside():
    assert validate_day(MONDAY, [b("12:00", "10:00", ref="r")]).block_errors["r"]
    assert validate_day(MONDAY, [b("09:00", "12:00", "11:00", "12:30", ref="r")]).block_errors["r"]
    assert validate_day(MONDAY, [b("09:00", "12:00", "11:00", None, ref="r")]).block_errors["r"]


def test_overlap_across_blocks():
    result = validate_day(MONDAY, [b("09:00", "12:00", ref=1), b("11:30", "13:00", ref=2)])
    assert 2 in result.block_errors


def test_ten_hour_limit():
    # 08:00-19:00 with 45 min break = 10:15 net
    result = validate_day(MONDAY, [b("08:00", "19:00", "12:00", "12:45")])
    assert any("10 hours" in e for e in result.day_errors)
    # exactly 10:00 net with 45 min break is fine (no stretch > 6h)
    assert validate_day(MONDAY, [b("08:00", "18:45", "12:00", "12:45")]).ok


def test_break_required_after_six_hours():
    # 6:30 net without pause
    result = validate_day(MONDAY, [b("09:00", "15:30")])
    assert not result.ok
    # 6:30 net with 30 min pause
    assert validate_day(MONDAY, [b("09:00", "16:00", "12:00", "12:30")]).ok
    # exactly 6:00 without pause is allowed
    assert validate_day(MONDAY, [b("09:00", "15:00")]).ok


def test_gap_between_blocks_counts_as_break():
    assert validate_day(MONDAY, [b("08:00", "12:00"), b("12:30", "15:00")]).ok


def test_short_breaks_do_not_count():
    # two 10-minute gaps = not a valid break; 6:40 net
    result = validate_day(MONDAY, [b("08:00", "11:00"), b("11:10", "13:00"), b("13:10", "15:00")])
    assert not result.ok


def test_45_minutes_after_nine_hours():
    # 9:15 net with 30 min break -> not enough
    assert not validate_day(MONDAY, [b("08:00", "17:45", "12:00", "12:30")]).ok
    # 9:15 net with 45 min break (15 + 30) -> ok
    blocks = [b("08:00", "11:00"), b("11:15", "14:00"), b("14:30", "18:00")]
    assert validate_day(MONDAY, blocks).ok


def test_no_more_than_six_hours_in_a_row():
    # 6:30 continuous, then long break; total break large but stretch too long
    result = validate_day(MONDAY, [b("08:00", "14:30"), b("16:00", "17:00")])
    assert any("6 hours in a row" in e for e in result.day_errors)
