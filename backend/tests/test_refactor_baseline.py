"""Baseline for the current calculator and severity results.

These expected numbers are what the functions return today. A later
refactor must keep them. The functions themselves are not changed here.
"""

from decimal import Decimal

import pytest

from app.calculator import calculate_rupee_impact
from app.severity import severity_label

_TRANSPORT = 4000
_FOOD = 18000
_FUEL = 3000
_SALARY = 30000


def _impact(change_percent):
    return calculate_rupee_impact(_TRANSPORT, _FOOD, _FUEL, Decimal(change_percent))


def test_rupee_impact_for_the_current_household():
    """Salary 30000, food 18000, transport 4000, fuel 3000."""
    assert _impact("20") == {
        "transport_impact": 240,
        "food_impact": 720,
        "fuel_impact": 600,
        "total_impact": 1560,
    }
    assert _impact("7.37") == {
        "transport_impact": 88,
        "food_impact": 265,
        "fuel_impact": 221,
        "total_impact": 574,
    }
    assert _impact("-2.95") == {
        "transport_impact": -35,
        "food_impact": -106,
        "fuel_impact": -89,
        "total_impact": -230,
    }
    assert _impact("0") == {
        "transport_impact": 0,
        "food_impact": 0,
        "fuel_impact": 0,
        "total_impact": 0,
    }
    assert _impact("50") == {
        "transport_impact": 600,
        "food_impact": 1800,
        "fuel_impact": 1500,
        "total_impact": 3900,
    }


def test_severity_of_those_impacts_at_salary_30000():
    assert severity_label(1560, _SALARY) == "High"
    assert severity_label(574, _SALARY) == "Low"
    assert severity_label(-230, _SALARY) == "Low"
    assert severity_label(0, _SALARY) == "Low"
    assert severity_label(3900, _SALARY) == "High"


def test_severity_on_and_around_each_limit():
    """Shares of salary 30000: 600 is 0.02, 1500 is 0.05, 3000 is 0.10.

    A share exactly on a limit gets the higher label. 0.10 is already
    inside High, so one rupee under it stays High.
    """
    assert severity_label(599, _SALARY) == "Low"
    assert severity_label(600, _SALARY) == "Medium"
    assert severity_label(601, _SALARY) == "Medium"

    assert severity_label(1499, _SALARY) == "Medium"
    assert severity_label(1500, _SALARY) == "High"
    assert severity_label(1501, _SALARY) == "High"

    assert severity_label(2999, _SALARY) == "High"
    assert severity_label(3000, _SALARY) == "High"
    assert severity_label(3001, _SALARY) == "High"

    assert severity_label(-600, _SALARY) == "Medium"
    assert severity_label(-1500, _SALARY) == "High"
    assert severity_label(-3000, _SALARY) == "High"


def test_salary_of_zero_is_rejected():
    with pytest.raises(ValueError, match="salary must be a positive number"):
        severity_label(100, 0)


def test_a_missing_salary_or_impact_is_not_accepted():
    with pytest.raises(TypeError):
        severity_label(100, None)
    with pytest.raises(TypeError):
        severity_label(None, _SALARY)
