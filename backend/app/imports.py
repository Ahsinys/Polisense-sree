"""Save petrol-price and CPI rows from an admin CSV upload.

A date or month that is already stored is updated. A bad data row is
reported and skipped. The other rows in the file are still saved.
"""

import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app import db
from app.models import CpiData, PetrolPrice

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MONTH_RE = re.compile(r"\d{4}-\d{2}")
_TWOPLACES = Decimal("0.01")
_MAX_AMOUNT = Decimal("999999.99")

_PETROL_COLUMNS = ("effective_date", "price_per_litre")
_CPI_COLUMNS = ("month", "transport_index", "food_index")


def import_csv(kind, text):
    """Import one CSV document.

    Returns (error, result). error is a message when the file itself cannot
    be imported. result is None in that case, and no row is written.
    Otherwise result contains saved_count, rejected_count, and rejected.
    Row numbers are line numbers in the file. The header is line 1.
    """
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = _fieldnames(reader)
    required = _PETROL_COLUMNS if kind == "petrol" else _CPI_COLUMNS
    missing = [name for name in required if name not in fieldnames]
    if missing:
        listed = ", ".join(missing)
        return f"The CSV is missing columns: {listed}.", None

    saved_count = 0
    rejected = []
    for row_number, raw in enumerate(reader, start=2):
        row = {key.strip(): value for key, value in raw.items() if key}
        reason = _save_petrol_row(row) if kind == "petrol" else _save_cpi_row(row)
        if reason:
            rejected.append({"row": row_number, "reason": reason})
        else:
            saved_count += 1
            db.session.flush()

    db.session.commit()
    return None, {
        "saved_count": saved_count,
        "rejected_count": len(rejected),
        "rejected": rejected,
    }


def _fieldnames(reader):
    if not reader.fieldnames:
        return []
    return [name.strip() for name in reader.fieldnames if name and name.strip()]


def _save_petrol_row(row):
    effective_date, reason = _parse_date(row.get("effective_date"))
    if reason:
        return reason
    price, reason = _parse_positive(row.get("price_per_litre"), "price_per_litre")
    if reason:
        return reason

    existing = (
        PetrolPrice.query.filter_by(effective_date=effective_date)
        .order_by(PetrolPrice.id.desc())
        .first()
    )
    if existing is None:
        db.session.add(
            PetrolPrice(effective_date=effective_date, price_per_litre=price)
        )
    else:
        existing.price_per_litre = price
    return None


def _save_cpi_row(row):
    month, reason = _parse_month(row.get("month"))
    if reason:
        return reason
    transport_index, reason = _parse_positive(
        row.get("transport_index"), "transport_index"
    )
    if reason:
        return reason
    food_index, reason = _parse_positive(row.get("food_index"), "food_index")
    if reason:
        return reason

    existing = (
        CpiData.query.filter_by(month=month).order_by(CpiData.id.desc()).first()
    )
    if existing is None:
        db.session.add(
            CpiData(
                month=month,
                transport_index=transport_index,
                food_index=food_index,
            )
        )
    else:
        existing.transport_index = transport_index
        existing.food_index = food_index
    return None


def _parse_date(value):
    text = "" if value is None else str(value).strip()
    if text == "":
        return None, "effective_date is required."
    if _DATE_RE.fullmatch(text) is None:
        return None, "effective_date must be a date in YYYY-MM-DD form."
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None, "effective_date must be a date in YYYY-MM-DD form."
    return parsed, None


def _parse_month(value):
    """Read YYYY-MM and store the first day of that month."""
    text = "" if value is None else str(value).strip()
    if text == "":
        return None, "month is required."
    if _MONTH_RE.fullmatch(text) is None:
        return None, "month must be a month in YYYY-MM form."
    try:
        parsed = datetime.strptime(text, "%Y-%m")
    except ValueError:
        return None, "month must be a month in YYYY-MM form."
    return parsed.date().replace(day=1), None


def _parse_positive(value, field):
    text = "" if value is None else str(value).strip()
    if text == "":
        return None, f"{field} is required."
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None, f"{field} must be a positive number."
    if not number.is_finite() or number <= 0:
        return None, f"{field} must be a positive number."
    amount = number.quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    if amount > _MAX_AMOUNT:
        return None, f"{field} must be a positive number."
    return amount, None
