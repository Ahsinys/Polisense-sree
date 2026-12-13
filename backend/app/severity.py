"""Severity of a petrol-price impact as a share of monthly salary.

share = abs(total impact) / salary

A share exactly on a limit gets the higher label.

  share < SEVERITY_LOW_LIMIT                        -> Low
  SEVERITY_LOW_LIMIT <= share < SEVERITY_MEDIUM_LIMIT -> Medium
  share >= SEVERITY_MEDIUM_LIMIT                     -> High

High is the top label, so a share exactly on SEVERITY_HIGH_LIMIT stays
High. That limit sits inside the High band. High already begins on
SEVERITY_MEDIUM_LIMIT, because the higher label at that boundary is High.
"""

from decimal import Decimal

from app.settings import (
    SEVERITY_HIGH_LIMIT,
    SEVERITY_LABEL_HIGH,
    SEVERITY_LABEL_LOW,
    SEVERITY_LABEL_MEDIUM,
    SEVERITY_LOW_LIMIT,
    SEVERITY_MEDIUM_LIMIT,
)


def _label_for_share(share, low_limit, medium_limit, high_limit):
    """Pick the label by walking the limits from the top.

    A share exactly on a limit gets the higher label. The high limit and
    the medium limit both map to High, so a share on the high limit stays
    High. Anything below the low limit is Low.
    """
    ordered = (
        (high_limit, SEVERITY_LABEL_HIGH),
        (medium_limit, SEVERITY_LABEL_HIGH),
        (low_limit, SEVERITY_LABEL_MEDIUM),
    )
    for limit, label in ordered:
        if share >= limit:
            return label
    return SEVERITY_LABEL_LOW


def severity_label(total_impact, salary, limits=None):
    """Return Low, Medium, or High for this impact and salary.

    The sign of total_impact does not matter. A fall of 500 rupees is
    judged on the same share of salary as a rise of 500 rupees.

    limits is (low, medium, high). When it is omitted, those three values
    are the placeholders in app.settings (0.02, 0.05, and 0.10).
    """
    salary_amount = Decimal(salary)
    if salary_amount <= 0:
        raise ValueError("salary must be a positive number")

    if limits is None:
        limits = (SEVERITY_LOW_LIMIT, SEVERITY_MEDIUM_LIMIT, SEVERITY_HIGH_LIMIT)
    low_value, medium_value, high_value = limits

    share = abs(Decimal(total_impact)) / salary_amount
    low_limit = Decimal(str(low_value))
    medium_limit = Decimal(str(medium_value))
    high_limit = Decimal(str(high_value))

    return _label_for_share(share, low_limit, medium_limit, high_limit)
