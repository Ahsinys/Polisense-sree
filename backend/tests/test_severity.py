"""PS-5 severity.

Labels use abs(total impact) / salary and the limits in app/settings.py.
A share exactly on a limit gets the higher label. High is the top label,
so the high limit stays High.
"""

from decimal import Decimal

from app.severity import severity_label
from app.settings import (
    SEVERITY_HIGH_LIMIT,
    SEVERITY_LOW_LIMIT,
    SEVERITY_MEDIUM_LIMIT,
)

_SALARY = Decimal("1000000")
_LOW = Decimal(str(SEVERITY_LOW_LIMIT))
_MEDIUM = Decimal(str(SEVERITY_MEDIUM_LIMIT))
_HIGH = Decimal(str(SEVERITY_HIGH_LIMIT))


def _impact(share):
    """Whole-rupee impact that is exactly this share of the test salary."""
    return _SALARY * Decimal(share)


def test_low_medium_and_high_labels():
    """One share clearly inside each label, using the current limits."""
    assert _LOW < _MEDIUM < _HIGH

    assert severity_label(0, _SALARY) == "Low"
    assert severity_label(_impact(_LOW / 2), _SALARY) == "Low"

    midpoint = (_LOW + _MEDIUM) / 2
    assert severity_label(_impact(midpoint), _SALARY) == "Medium"

    between_medium_and_high = (_MEDIUM + _HIGH) / 2
    assert severity_label(_impact(between_medium_and_high), _SALARY) == "High"
    assert severity_label(_impact(_HIGH + Decimal("0.05")), _SALARY) == "High"


def test_each_limit_boundary_gets_the_higher_label():
    """Exactly on a limit steps up. One rupee under stays on the lower side.

    With the placeholders, salary 1000000 means:
      20000 (2%) is Medium, 19999 is Low
      50000 (5%) is High, 49999 is Medium
      100000 (10%) is High, and 99999 is still High
    """
    assert severity_label(_impact(_LOW) - 1, _SALARY) == "Low"
    assert severity_label(_impact(_LOW), _SALARY) == "Medium"

    assert severity_label(_impact(_MEDIUM) - 1, _SALARY) == "Medium"
    assert severity_label(_impact(_MEDIUM), _SALARY) == "High"

    assert severity_label(_impact(_HIGH) - 1, _SALARY) == "High"
    assert severity_label(_impact(_HIGH), _SALARY) == "High"
    assert severity_label(_impact(_HIGH) + 1, _SALARY) == "High"


def test_negative_total_uses_the_absolute_share():
    """A fall is judged on the same share of salary as a rise of that size."""
    on_low_limit = _impact(_LOW)
    below_low_limit = _impact(_LOW) - 1
    on_medium_limit = _impact(_MEDIUM)

    assert severity_label(-on_low_limit, _SALARY) == "Medium"
    assert severity_label(on_low_limit, _SALARY) == "Medium"
    assert severity_label(-below_low_limit, _SALARY) == "Low"
    assert severity_label(-on_medium_limit, _SALARY) == "High"


def test_calculate_returns_severity_with_the_rupee_results(client):
    """The analysis response carries the label next to the rupee amounts.

    Salary 100000 and a 10% rise on transport 100, food 100, fuel 19950:
      transport = 100 x 0.03 = 3
      food = 100 x 0.02 = 2
      fuel = 19950 x 0.10 = 1995
      total = 2000, which is exactly 2% of 100000, so the label is Medium.
    The same total with a minus sign is still Medium.
    """
    registered = client.post(
        "/api/register",
        json={"email": "ali@example.com", "password": "secret12"},
    )
    assert registered.status_code == 201
    saved = client.put(
        "/api/expenses",
        json={
            "salary": 100000,
            "transport_cost": 100,
            "food_cost": 100,
            "fuel_cost": 19950,
        },
    )
    assert saved.status_code == 200

    rise = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert rise.status_code == 200
    assert rise.get_json() == {
        "transport_impact": 3,
        "food_impact": 2,
        "fuel_impact": 1995,
        "total_impact": 2000,
        "severity": "Medium",
        "weight_source": {"transport": "default", "food": "default"},
        "weight_confidence": {"transport": None, "food": None},
        "transport_factor": "0.3",
        "food_factor": "0.2",
    }

    fall = client.post("/api/analysis/calculate", json={"change_percent": -10})
    assert fall.status_code == 200
    assert fall.get_json()["total_impact"] == -2000
    assert fall.get_json()["severity"] == "Medium"
