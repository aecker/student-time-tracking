from decimal import ROUND_HALF_UP, Decimal

from django import template

register = template.Library()


def _round(minutes):
    return int(Decimal(minutes or 0).quantize(Decimal(1), rounding=ROUND_HALF_UP))


@register.filter
def hm(minutes):
    """Minutes as h:mm, e.g. 450 -> 7:30."""
    m = _round(minutes)
    sign = "−" if m < 0 else ""
    m = abs(m)
    return f"{sign}{m // 60}:{m % 60:02d}"


@register.filter
def signed_hm(minutes):
    """Minutes as +h:mm / −h:mm."""
    m = _round(minutes)
    return ("+" if m > 0 else "") + hm(m)


@register.filter
def sign_class(minutes):
    m = _round(minutes)
    return "text-success" if m > 0 else "text-danger" if m < 0 else "text-body-secondary"


@register.filter
def hours(value):
    """Decimal hours with up to two decimals."""
    value = Decimal(value or 0).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value:.2f}".rstrip("0").rstrip(".") if value % 1 else f"{value:.0f}"
