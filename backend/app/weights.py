"""Learn transport and food weights from petrol prices and CPI.

The calculator stays pure: it only receives the factors this module picks.
When a fit is rejected, or USE_LEARNED_WEIGHTS is off, the settings
placeholders are returned.
"""

from __future__ import annotations

import calendar
import math
from datetime import date
from decimal import Decimal

import numpy as np
import statsmodels.api as sm
from flask import current_app, has_app_context

from app.models import CpiData, PetrolPrice
from app.settings import FIXED_FOOD_VALUE, FIXED_TRANSPORT_VALUE

_CACHE = None


def refresh():
    """Drop the in-memory weight cache so the next call refits."""
    global _CACHE
    _CACHE = None


def monthly_petrol_average(rows):
    """Day-weighted average petrol price for each calendar month.

    rows are (effective_date, price) sorted by date ascending. For each day
    of a month, the price in force is the latest row with effective_date on
    or before that day. Months before the first row are skipped. The last
    month that still has a price in force is included.
    """
    if not rows:
        return {}

    prepared = []
    for effective_date, price in rows:
        prepared.append((effective_date, Decimal(str(price))))
    prepared.sort(key=lambda item: item[0])

    first_date = prepared[0][0]
    last_date = prepared[-1][0]
    start_month = date(first_date.year, first_date.month, 1)
    end_month = date(last_date.year, last_date.month, 1)

    result = {}
    month = start_month
    while month <= end_month:
        days_in_month = calendar.monthrange(month.year, month.month)[1]
        total = Decimal("0")
        counted = 0
        for day in range(1, days_in_month + 1):
            day_date = date(month.year, month.month, day)
            price = _price_on_or_before(prepared, day_date)
            if price is None:
                continue
            total += price
            counted += 1
        if counted > 0:
            key = f"{month.year:04d}-{month.month:02d}"
            result[key] = total / Decimal(counted)
        if month.month == 12:
            month = date(month.year + 1, 1, 1)
        else:
            month = date(month.year, month.month + 1, 1)
    return result


def _price_on_or_before(rows, day_date):
    price = None
    for effective_date, value in rows:
        if effective_date <= day_date:
            price = value
        else:
            break
    return price


def fit_from_pct(x, y, fixed_weight, min_pairs=24):
    """Fit petrol % -> index % with a holdout check against fixed_weight."""
    try:
        if len(x) != len(y):
            return _rejected("x and y must have the same length")
        n = len(x)
        if n == 0:
            return _rejected("no pairs")

        n_test = max(12, math.ceil(0.20 * n))
        if n_test >= n:
            return _rejected("not enough pairs for a holdout")

        n_train = n - n_test
        x_train = np.asarray(x[:n_train], dtype=float)
        y_train = np.asarray(y[:n_train], dtype=float)
        x_test = np.asarray(x[n_train:], dtype=float)
        y_test = np.asarray(y[n_train:], dtype=float)

        train_model = sm.OLS(y_train, sm.add_constant(x_train)).fit()
        # params: intercept, slope
        slope = float(train_model.params[1])
        p_value = float(train_model.pvalues[1])
        r_squared = float(train_model.rsquared)

        fixed = float(fixed_weight)
        holdout_mae_learned = float(np.mean(np.abs(y_test - slope * x_test)))
        holdout_mae_fixed = float(np.mean(np.abs(y_test - fixed * x_test)))

        if n_train < min_pairs:
            return _rejected(
                "training pairs below minimum",
                slope=slope,
                p_value=p_value,
                r_squared=r_squared,
                n_train=n_train,
                n_test=n_test,
                holdout_mae_learned=holdout_mae_learned,
                holdout_mae_fixed=holdout_mae_fixed,
            )
        if not (0 < slope <= 1):
            return _rejected(
                "slope outside (0, 1]",
                slope=slope,
                p_value=p_value,
                r_squared=r_squared,
                n_train=n_train,
                n_test=n_test,
                holdout_mae_learned=holdout_mae_learned,
                holdout_mae_fixed=holdout_mae_fixed,
            )
        if p_value >= 0.05:
            return _rejected(
                "slope p-value not below 0.05",
                slope=slope,
                p_value=p_value,
                r_squared=r_squared,
                n_train=n_train,
                n_test=n_test,
                holdout_mae_learned=holdout_mae_learned,
                holdout_mae_fixed=holdout_mae_fixed,
            )
        if holdout_mae_learned >= holdout_mae_fixed:
            return _rejected(
                "learned weight worse than fixed on holdout",
                slope=slope,
                p_value=p_value,
                r_squared=r_squared,
                n_train=n_train,
                n_test=n_test,
                holdout_mae_learned=holdout_mae_learned,
                holdout_mae_fixed=holdout_mae_fixed,
            )

        full_model = sm.OLS(
            np.asarray(y, dtype=float),
            sm.add_constant(np.asarray(x, dtype=float)),
        ).fit()
        final_slope = float(full_model.params[1])
        confidence = "strong" if r_squared >= 0.5 else "weak"
        factor = f"{final_slope:.4f}"
        return {
            "accepted": True,
            "factor": factor,
            "slope": final_slope,
            "p_value": p_value,
            "r_squared": r_squared,
            "n_train": n_train,
            "n_test": n_test,
            "holdout_mae_learned": holdout_mae_learned,
            "holdout_mae_fixed": holdout_mae_fixed,
            "confidence": confidence,
            "reason": "accepted",
        }
    except Exception as error:  # noqa: BLE001 - never raise from a fit
        return _rejected(f"fit failed: {error}")


def _rejected(
    reason,
    slope=None,
    p_value=None,
    r_squared=None,
    n_train=None,
    n_test=None,
    holdout_mae_learned=None,
    holdout_mae_fixed=None,
):
    return {
        "accepted": False,
        "factor": None,
        "slope": slope,
        "p_value": p_value,
        "r_squared": r_squared,
        "n_train": n_train,
        "n_test": n_test,
        "holdout_mae_learned": holdout_mae_learned,
        "holdout_mae_fixed": holdout_mae_fixed,
        "confidence": None,
        "reason": reason,
    }


def fit_weight(
    petrol_by_month,
    index_by_month,
    fixed_weight,
    earliest_month="2019-07",
    min_pairs=24,
):
    """Build consecutive monthly percent changes and fit one weight."""
    try:
        months = sorted(
            set(petrol_by_month) & set(index_by_month),
            key=lambda key: key,
        )
        months = [month for month in months if month >= earliest_month]

        x = []
        y = []
        for previous, current in zip(months, months[1:]):
            if not _consecutive_months(previous, current):
                continue
            petrol_prev = Decimal(str(petrol_by_month[previous]))
            petrol_curr = Decimal(str(petrol_by_month[current]))
            index_prev = Decimal(str(index_by_month[previous]))
            index_curr = Decimal(str(index_by_month[current]))
            if petrol_prev == 0 or index_prev == 0:
                continue
            x.append(float((petrol_curr / petrol_prev - 1) * 100))
            y.append(float((index_curr / index_prev - 1) * 100))

        return fit_from_pct(x, y, fixed_weight, min_pairs=min_pairs)
    except Exception as error:  # noqa: BLE001
        return _rejected(f"fit_weight failed: {error}")


def _consecutive_months(earlier, later):
    year_a, month_a = int(earlier[:4]), int(earlier[5:7])
    year_b, month_b = int(later[:4]), int(later[5:7])
    if month_a == 12:
        return year_b == year_a + 1 and month_b == 1
    return year_b == year_a and month_b == month_a + 1


def fit_current(session=None):
    """Fit transport and food from the tables as they are right now.

    Returns {"transport": fit, "food": fit}. It never reads or writes the
    in-memory cache, so a retraining run always sees the current data.
    """
    petrol_rows = _load_petrol_rows(session)
    transport_index, food_index = _load_cpi_indexes(session)
    petrol_by_month = monthly_petrol_average(petrol_rows)
    return {
        "transport": fit_weight(
            petrol_by_month, transport_index, FIXED_TRANSPORT_VALUE
        ),
        "food": fit_weight(petrol_by_month, food_index, FIXED_FOOD_VALUE),
    }


def get_weights(session=None):
    """Return (transport_factor, food_factor, info) for the calculator.

    info has source and confidence for each factor. Learned factors are
    Decimal strings converted with Decimal(...); defaults use Decimal(str(...)).
    """
    global _CACHE
    if _CACHE is not None:
        return _CACHE

    default_transport = Decimal(str(FIXED_TRANSPORT_VALUE))
    default_food = Decimal(str(FIXED_FOOD_VALUE))
    info = {
        "transport": {"source": "default", "confidence": None},
        "food": {"source": "default", "confidence": None},
        "transport_fit": None,
        "food_fit": None,
    }

    use_learned = True
    if has_app_context():
        use_learned = bool(current_app.config.get("USE_LEARNED_WEIGHTS", True))
    if not use_learned:
        result = (default_transport, default_food, info)
        _CACHE = result
        return result

    try:
        fits = fit_current(session)
        transport_fit = fits["transport"]
        food_fit = fits["food"]
        info["transport_fit"] = transport_fit
        info["food_fit"] = food_fit

        transport = default_transport
        food = default_food
        if transport_fit.get("accepted"):
            transport = Decimal(transport_fit["factor"])
            info["transport"] = {
                "source": "learned",
                "confidence": transport_fit.get("confidence"),
            }
        if food_fit.get("accepted"):
            food = Decimal(food_fit["factor"])
            info["food"] = {
                "source": "learned",
                "confidence": food_fit.get("confidence"),
            }
        result = (transport, food, info)
        _CACHE = result
        return result
    except Exception:  # noqa: BLE001
        result = (default_transport, default_food, info)
        _CACHE = result
        return result


def _load_petrol_rows(session):
    query = PetrolPrice.query
    if session is not None:
        query = session.query(PetrolPrice)
    rows = query.order_by(
        PetrolPrice.effective_date.asc(), PetrolPrice.id.asc()
    ).all()
    return [(row.effective_date, row.price_per_litre) for row in rows]


def _load_cpi_indexes(session):
    query = CpiData.query
    if session is not None:
        query = session.query(CpiData)
    rows = query.order_by(CpiData.month.asc(), CpiData.id.asc()).all()
    transport = {}
    food = {}
    for row in rows:
        key = f"{row.month.year:04d}-{row.month.month:02d}"
        # Newest id for a month wins if duplicates exist.
        transport[key] = row.transport_index
        food[key] = row.food_index
    return transport, food
