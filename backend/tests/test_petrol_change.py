"""PS-3 manual petrol price change.

Rupees mode divides by the latest PetrolPrice. Percent mode returns the
value as a percent. Increases and decreases are allowed, zero is not, and
a bad value produces an error with no change_percent.
"""

from datetime import date
from decimal import Decimal

import pytest

from app import db
from app.models import Analysis, PetrolPrice
from app.petrol import rupees_to_change_percent

_PASSWORD = "secret12"


def test_rupees_to_change_percent_formula():
    """change_percent = value / price_per_litre * 100."""
    assert rupees_to_change_percent(25, Decimal("250")) == Decimal("10")
    assert rupees_to_change_percent(-10, 200) == Decimal("-5")
    assert rupees_to_change_percent(Decimal("10"), Decimal("3")) == (
        Decimal(10) / Decimal(3) * Decimal(100)
    )
    with pytest.raises(ValueError):
        rupees_to_change_percent(5, 0)


def _register(client, email="ali@example.com"):
    response = client.post(
        "/api/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201


def _add_price(app, iso_date, price):
    with app.app_context():
        db.session.add(
            PetrolPrice(
                effective_date=date.fromisoformat(iso_date),
                price_per_litre=Decimal(price),
            )
        )
        db.session.commit()


def _analysis_count(app):
    with app.app_context():
        return Analysis.query.count()


def test_rupees_mode_uses_the_latest_petrol_price(client, app):
    """Rs per litre becomes a percent of the newest stored price."""
    _register(client)
    missing = client.post(
        "/api/petrol-change",
        json={"mode": "rupees", "value": 25},
    )
    assert missing.status_code == 400
    assert missing.get_json() == {"error": "No petrol price is stored yet."}
    assert "change_percent" not in missing.get_json()

    _add_price(app, "2024-01-01", "200.00")
    _add_price(app, "2025-06-01", "250.00")

    increase = client.post(
        "/api/petrol-change",
        json={"mode": "rupees", "value": 25},
    )
    assert increase.status_code == 200
    assert increase.get_json()["change_percent"] == "10.00"

    decrease = client.post(
        "/api/petrol-change",
        json={"mode": "rupees", "value": -25},
    )
    assert decrease.status_code == 200
    assert decrease.get_json()["change_percent"] == "-10.00"
    assert _analysis_count(app) == 0


def test_percent_mode_accepts_increase_and_decrease(client, app):
    """A percent is returned as itself, including when a price row exists."""
    _register(client)
    _add_price(app, "2025-06-01", "250.00")

    increase = client.post(
        "/api/petrol-change",
        json={"mode": "percent", "value": 12.5},
    )
    assert increase.status_code == 200
    assert increase.get_json() == {"mode": "percent", "change_percent": "12.50"}

    decrease = client.post(
        "/api/petrol-change",
        json={"mode": "percent", "value": -4},
    )
    assert decrease.status_code == 200
    assert decrease.get_json()["change_percent"] == "-4.00"


@pytest.mark.parametrize(
    "mode,value",
    [
        ("percent", 0),
        ("percent", "0"),
        ("rupees", 0),
        ("rupees", "0.00"),
    ],
)
def test_zero_change_is_rejected(client, app, mode, value):
    """Zero is not an increase or a decrease, so it is rejected."""
    _register(client)
    _add_price(app, "2025-06-01", "250.00")
    response = client.post(
        "/api/petrol-change",
        json={"mode": mode, "value": value},
    )
    assert response.status_code == 400
    assert response.get_json() == {"error": "value must not be zero."}
    assert _analysis_count(app) == 0


def test_invalid_value_returns_no_result(client, app):
    """An empty, missing, or non-numeric value is an error with no percent."""
    _register(client)
    _add_price(app, "2025-06-01", "250.00")

    cases = [
        ("missing", None, True, "value is required."),
        ("empty", "", False, "value is required."),
        ("blank", "   ", False, "value is required."),
        ("null", None, False, "value is required."),
        ("non-numeric", "abc", False, "value must be a number."),
        ("boolean", True, False, "value must be a number."),
    ]
    for mode in ("percent", "rupees"):
        for name, value, omit, expected in cases:
            payload = {"mode": mode}
            if not omit:
                payload["value"] = value
            response = client.post("/api/petrol-change", json=payload)
            assert response.status_code == 400, (mode, name)
            assert response.get_json() == {"error": expected}, (mode, name)
            assert "change_percent" not in response.get_json()

    bad_mode = client.post(
        "/api/petrol-change",
        json={"mode": "litres", "value": 5},
    )
    assert bad_mode.status_code == 400
    assert bad_mode.get_json() == {"error": "mode must be percent or rupees."}
    assert _analysis_count(app) == 0


def test_petrol_change_requires_login(client):
    """POST /api/petrol-change returns 401 when nobody is logged in."""
    response = client.post(
        "/api/petrol-change",
        json={"mode": "percent", "value": 5},
    )
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required."}

    _register(client)
    assert client.post("/api/logout").status_code == 200
    after_logout = client.post(
        "/api/petrol-change",
        json={"mode": "percent", "value": 5},
    )
    assert after_logout.status_code == 401
    assert after_logout.get_json()["error"] == "Login required."
