"""Read stored petrol prices and CPI rows for a date range.

from and to are optional. Each may be YYYY-MM-DD or YYYY-MM.
A month used as from is the first day of that month.
A month used as to is the last day of that month, so the whole month is included.
Both ends are inclusive.
"""

import calendar
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from app.models import CpiData, PetrolPrice

_DAY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MONTH_RE = re.compile(r"\d{4}-\d{2}")
_TWOPLACES = Decimal("0.01")
_BOUND_ERROR = "{name} must be a date in YYYY-MM-DD or YYYY-MM form."


def money_text(value):
    amount = Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def parse_bounds(from_text, to_text):
    """Return (start, end) dates, or an error message.

    A missing or blank value means that side of the range is open.
    """
    start, message = _parse_bound(from_text, "from", end=False)
    if message:
        return None, message
    end, message = _parse_bound(to_text, "to", end=True)
    if message:
        return None, message
    if start is not None and end is not None and start > end:
        return None, "from must be on or before to."
    return (start, end), None


def petrol_rows(start, end):
    query = PetrolPrice.query
    if start is not None:
        query = query.filter(PetrolPrice.effective_date >= start)
    if end is not None:
        query = query.filter(PetrolPrice.effective_date <= end)
    rows = query.order_by(PetrolPrice.effective_date.asc(), PetrolPrice.id.asc()).all()
    return [
        {
            "effective_date": row.effective_date.isoformat(),
            "price_per_litre": money_text(row.price_per_litre),
        }
        for row in rows
    ]


def cpi_rows(start, end):
    query = CpiData.query
    if start is not None:
        query = query.filter(CpiData.month >= start)
    if end is not None:
        query = query.filter(CpiData.month <= end)
    rows = query.order_by(CpiData.month.asc(), CpiData.id.asc()).all()
    return [
        {
            "month": row.month.isoformat(),
            "transport_index": money_text(row.transport_index),
            "food_index": money_text(row.food_index),
        }
        for row in rows
    ]


def _parse_bound(value, name, end):
    if value is None:
        return None, None
    if not isinstance(value, str):
        return None, _BOUND_ERROR.format(name=name)
    text = value.strip()
    if text == "":
        return None, None
    if _DAY_RE.fullmatch(text):
        try:
            return datetime.strptime(text, "%Y-%m-%d").date(), None
        except ValueError:
            return None, _BOUND_ERROR.format(name=name)
    if _MONTH_RE.fullmatch(text):
        try:
            parsed = datetime.strptime(text, "%Y-%m")
        except ValueError:
            return None, _BOUND_ERROR.format(name=name)
        year, month = parsed.year, parsed.month
        day = calendar.monthrange(year, month)[1] if end else 1
        return datetime(year, month, day).date(), None
    return None, _BOUND_ERROR.format(name=name)
