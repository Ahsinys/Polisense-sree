"""Find a past petrol change close to the one the user is calculating.

Uses monthly petrol averages and CPI transport/food percent changes.
Nothing is written to the database.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from app.models import CpiData, PetrolPrice
from app.weights import monthly_petrol_average

_TWOPLACES = Decimal("0.01")
_NOT_FOUND = "No similar past change in the data"


def find_similar_change(
    change_percent,
    petrol_by_month,
    cpi_by_month,
    earliest_month="2019-07",
    min_tolerance=2.0,
    relative_tolerance=0.25,
):
    """Return the closest same-sign past petrol change within tolerance.

    Never raises. change_percent of 0 always returns found False.
    """
    try:
        target = Decimal(str(change_percent))
        if target == 0:
            return _empty()

        months = sorted(
            set(petrol_by_month) & set(cpi_by_month),
            key=lambda key: key,
        )
        months = [month for month in months if month >= earliest_month]

        tolerance = max(
            Decimal(str(min_tolerance)),
            Decimal(str(relative_tolerance)) * abs(target),
        )

        best = None
        for previous, current in zip(months, months[1:]):
            if not _consecutive_months(previous, current):
                continue
            petrol_prev = Decimal(str(petrol_by_month[previous]))
            petrol_curr = Decimal(str(petrol_by_month[current]))
            if petrol_prev == 0:
                continue
            cpi_prev = cpi_by_month[previous]
            cpi_curr = cpi_by_month[current]
            transport_prev = Decimal(str(cpi_prev["transport"]))
            transport_curr = Decimal(str(cpi_curr["transport"]))
            food_prev = Decimal(str(cpi_prev["food"]))
            food_curr = Decimal(str(cpi_curr["food"]))
            if transport_prev == 0 or food_prev == 0:
                continue

            petrol_pct = (petrol_curr / petrol_prev - 1) * Decimal(100)
            if petrol_pct == 0:
                continue
            if (petrol_pct > 0) != (target > 0):
                continue

            distance = abs(petrol_pct - target)
            if distance > tolerance:
                continue

            transport_pct = (transport_curr / transport_prev - 1) * Decimal(100)
            food_pct = (food_curr / food_prev - 1) * Decimal(100)
            candidate = {
                "month": current,
                "petrol_change_pct": petrol_pct,
                "transport_cpi_change_pct": transport_pct,
                "food_cpi_change_pct": food_pct,
                "distance": distance,
            }
            if best is None:
                best = candidate
                continue
            if distance < best["distance"] or (
                distance == best["distance"] and current > best["month"]
            ):
                best = candidate

        if best is None:
            return _empty()

        return {
            "found": True,
            "month": best["month"],
            "petrol_change_pct": _pct_text(best["petrol_change_pct"]),
            "transport_cpi_change_pct": _pct_text(best["transport_cpi_change_pct"]),
            "food_cpi_change_pct": _pct_text(best["food_cpi_change_pct"]),
            "distance": _pct_text(best["distance"]),
            "message": "",
        }
    except Exception:  # noqa: BLE001 - never raise
        return _empty()


def get_similar(change_percent):
    """Load petrol and CPI series and find a similar past change."""
    try:
        petrol_rows = (
            PetrolPrice.query.order_by(
                PetrolPrice.effective_date.asc(), PetrolPrice.id.asc()
            ).all()
        )
        petrol_by_month = monthly_petrol_average(
            [(row.effective_date, row.price_per_litre) for row in petrol_rows]
        )

        cpi_rows = CpiData.query.order_by(
            CpiData.month.asc(), CpiData.id.asc()
        ).all()
        cpi_by_month = {}
        for row in cpi_rows:
            key = f"{row.month.year:04d}-{row.month.month:02d}"
            cpi_by_month[key] = {
                "transport": row.transport_index,
                "food": row.food_index,
            }

        return find_similar_change(change_percent, petrol_by_month, cpi_by_month)
    except Exception:  # noqa: BLE001
        return _empty()


def _empty():
    return {
        "found": False,
        "month": None,
        "petrol_change_pct": None,
        "transport_cpi_change_pct": None,
        "food_cpi_change_pct": None,
        "distance": None,
        "message": _NOT_FOUND,
    }


def _pct_text(value):
    amount = Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def _consecutive_months(earlier, later):
    year_a, month_a = int(earlier[:4]), int(earlier[5:7])
    year_b, month_b = int(later[:4]), int(later[5:7])
    if month_a == 12:
        return year_b == year_a + 1 and month_b == 1
    return year_b == year_a and month_b == month_a + 1
