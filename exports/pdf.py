"""Weekly timesheet PDF: one A4 page per contract and ISO week."""

from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.utils import formats, timezone, translation
from django.utils.dates import MONTHS, WEEKDAYS_ABBR
from django.utils.translation import gettext as _
from fpdf import FPDF
from fpdf.fonts import FontFace

from timesheets.rules import fmt_minutes

from .service import week_days

FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONT = "DejaVu"


def _new_pdf() -> FPDF:
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_font(FONT, "", str(FONT_DIR / "DejaVuSans.ttf"))
    pdf.add_font(FONT, "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
    pdf.set_title(_("Timesheet"))
    return pdf


def _join_unique(values):
    out = []
    for v in values:
        if v not in out:
            out.append(v)
    return " / ".join(str(v) for v in out)


def _hm(t):
    return t.strftime("%H:%M") if t else ""


def _render_page(pdf: FPDF, export):
    contract = export.contract
    user = contract.user
    days = week_days(export.iso_year, export.iso_week)
    entries = contract.entries.filter(date__range=(days[0], days[-1])).order_by("date", "start")
    by_day = defaultdict(list)
    for e in entries:
        by_day[e.date].append(e)

    pdf.add_page()
    pdf.set_font(FONT, "B", 16)
    pdf.cell(0, 10, _("Timesheet"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    months = _join_unique(MONTHS[d.month] for d in (days[0], days[-1]))
    years = _join_unique(d.year for d in (days[0], days[-1]))
    header = [
        (_("Name"), user.full_name),
        (_("Matriculation number"), user.matriculation_number or "–"),
        (_("Calendar week"), str(export.iso_week)),
        (_("Month"), months),
        (_("Year"), years),
        (_("Period"), f"{days[0]:%d.%m.%Y} – {days[-1]:%d.%m.%Y}"),
        (_("Job description"), contract.description),
        (_("Cost center"), contract.cost_center),
        (_("Supervisor"), contract.supervisor),
        (
            _("Contract"),
            f"{contract.start_date:%d.%m.%Y} – {contract.end_date:%d.%m.%Y}, "
            + _("%(hours)s h/month") % {"hours": formats.number_format(contract.hours_per_month, 2)},
        ),
    ]
    for label, value in header:
        pdf.set_font(FONT, "B", 10)
        pdf.cell(48, 6, f"{label}:")
        pdf.set_font(FONT, "", 10)
        pdf.multi_cell(0, 6, value, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font(FONT, "", 9)
    headings = [
        _("Date"),
        _("Start"),
        _("Pause"),
        _("Pause (h)"),
        _("End"),
        _("Duration"),
        _("Sick"),
        _("Comment"),
    ]
    week_total = 0
    with pdf.table(
        col_widths=(30, 15, 25, 16, 15, 18, 12, 49),
        text_align=("LEFT", "CENTER", "CENTER", "CENTER", "CENTER", "CENTER", "CENTER", "LEFT"),
        headings_style=FontFace(emphasis="BOLD", fill_color=(230, 230, 230)),
        line_height=5.5,
    ) as table:
        row = table.row()
        for h in headings:
            row.cell(h)
        for day in days:
            day_label = f"{WEEKDAYS_ABBR[day.weekday()]} {day:%d.%m.%Y}"
            day_entries = by_day.get(day, [])
            if not day_entries:
                row = table.row()
                for value in (day_label, "–", "", "", "–", "", "", ""):
                    row.cell(value)
                continue
            for e in day_entries:
                week_total += e.duration_minutes
                pause = f"{_hm(e.pause_start)}–{_hm(e.pause_end)}" if e.pause_start else ""
                row = table.row()
                for value in (
                    day_label,
                    _hm(e.start),
                    pause,
                    fmt_minutes(e.pause_minutes) if e.pause_start else "",
                    _hm(e.end),
                    fmt_minutes(e.duration_minutes),
                    "✓" if e.is_sick else "",
                    e.comment,
                ):
                    row.cell(value)

    pdf.ln(3)
    pdf.set_font(FONT, "B", 11)
    pdf.cell(0, 7, f"{_('Total hours this week')}: {fmt_minutes(week_total)}", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(-22)
    pdf.set_font(FONT, "", 8)
    created = timezone.localtime(export.created_at)
    pdf.cell(
        0,
        5,
        _("Exported on %(date)s · Version %(version)d")
        % {"date": created.strftime("%d.%m.%Y %H:%M"), "version": export.version},
        align="R",
    )


def build_pdf(exports) -> bytes:
    """Render the given TimesheetExport records (saved or not) into one PDF."""
    with translation.override(settings.TIMESHEET_PDF_LANGUAGE):
        pdf = _new_pdf()
        for export in exports:
            _render_page(pdf, export)
        return bytes(pdf.output())
