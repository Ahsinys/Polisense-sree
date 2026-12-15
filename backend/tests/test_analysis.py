"""PS-4 rupee impact.

Hand-worked examples use the placeholders in app/settings.py:
FIXED_TRANSPORT_VALUE = 0.30 and FIXED_FOOD_VALUE = 0.20.
The route reads the logged-in user's expenses and does not save an analysis.
"""

from app.calculator import calculate_rupee_impact
from app.models import Analysis, Expense
from app.settings import FIXED_FOOD_VALUE, FIXED_TRANSPORT_VALUE

_PASSWORD = "secret12"


def test_settings_match_the_hand_worked_examples():
    """The worked examples below are for these placeholder weights."""
    assert FIXED_TRANSPORT_VALUE == 0.30
    assert FIXED_FOOD_VALUE == 0.20


def test_calculate_rupee_impact_hand_worked_examples():
    """Increase, decrease, and half-rupee rounding, worked out by hand.

    Rise of 10% on transport 10000, food 20000, fuel 5000:
      transport = 10000 x (10/100 x 0.30) = 10000 x 0.03 = 300
      food = 20000 x (10/100 x 0.20) = 20000 x 0.02 = 400
      fuel = 5000 x (10/100) = 500
      total = 300 + 400 + 500 = 1200

    Fall of 10% changes each sign:
      -300, -400, -500, total -1200

    Rise of 10% where each raw impact is 1.5 and rounds half up to 2:
      transport = 50 x 0.03 = 1.5 -> 2
      food = 75 x 0.02 = 1.5 -> 2
      fuel = 15 x 0.10 = 1.5 -> 2
      total = 2 + 2 + 2 = 6
      (the unrounded sum 4.5 would round to 5, so the total is the sum
      of the three rounded amounts)
    """
    assert calculate_rupee_impact(
        10000,
        20000,
        5000,
        10,
        transport_factor=FIXED_TRANSPORT_VALUE,
        food_factor=FIXED_FOOD_VALUE,
    ) == {
        "transport_impact": 300,
        "food_impact": 400,
        "fuel_impact": 500,
        "total_impact": 1200,
    }
    assert calculate_rupee_impact(
        10000,
        20000,
        5000,
        -10,
        transport_factor=FIXED_TRANSPORT_VALUE,
        food_factor=FIXED_FOOD_VALUE,
    ) == {
        "transport_impact": -300,
        "food_impact": -400,
        "fuel_impact": -500,
        "total_impact": -1200,
    }
    assert calculate_rupee_impact(
        50,
        75,
        15,
        10,
        transport_factor=FIXED_TRANSPORT_VALUE,
        food_factor=FIXED_FOOD_VALUE,
    ) == {
        "transport_impact": 2,
        "food_impact": 2,
        "fuel_impact": 2,
        "total_impact": 6,
    }
    assert calculate_rupee_impact(
        50,
        75,
        15,
        -10,
        transport_factor=FIXED_TRANSPORT_VALUE,
        food_factor=FIXED_FOOD_VALUE,
    ) == {
        "transport_impact": -2,
        "food_impact": -2,
        "fuel_impact": -2,
        "total_impact": -6,
    }


def _register(client, email):
    response = client.post(
        "/api/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201


def _save_expenses(client, transport, food, fuel):
    response = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": food,
            "transport_cost": transport,
            "fuel_cost": fuel,
        },
    )
    assert response.status_code == 200


def _analysis_count(app):
    with app.app_context():
        return Analysis.query.count()


def test_calculate_uses_saved_expenses_for_a_rise_and_a_fall(client, app):
    """POST /api/analysis/calculate returns the hand-worked impacts and saves nothing."""
    _register(client, "ali@example.com")
    missing = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert missing.status_code == 400
    assert missing.get_json() == {
        "error": "Save your monthly expenses before calculating the impact."
    }
    assert "total_impact" not in missing.get_json()

    _save_expenses(client, transport=10000, food=20000, fuel=5000)
    rise = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert rise.status_code == 200
    assert rise.get_json() == {
        "transport_impact": 300,
        "food_impact": 400,
        "fuel_impact": 500,
        "total_impact": 1200,
        "severity": "Low",
        "weight_source": {"transport": "default", "food": "default"},
        "weight_confidence": {"transport": None, "food": None},
        "transport_factor": "0.3",
        "food_factor": "0.2",
    }

    fall = client.post("/api/analysis/calculate", json={"change_percent": -10})
    assert fall.status_code == 200
    assert fall.get_json()["total_impact"] == -1200
    assert fall.get_json()["fuel_impact"] == -500

    _save_expenses(client, transport=50, food=75, fuel=15)
    rounded = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert rounded.status_code == 200
    assert rounded.get_json() == {
        "transport_impact": 2,
        "food_impact": 2,
        "fuel_impact": 2,
        "total_impact": 6,
        "severity": "Low",
        "weight_source": {"transport": "default", "food": "default"},
        "weight_confidence": {"transport": None, "food": None},
        "transport_factor": "0.3",
        "food_factor": "0.2",
    }
    assert _analysis_count(app) == 0
    with app.app_context():
        assert Expense.query.count() == 1


def test_calculate_uses_only_the_logged_in_users_expenses(client, app):
    """Another account does not see or change the first user's costs."""
    _register(client, "ali@example.com")
    _save_expenses(client, transport=10000, food=20000, fuel=5000)

    sara = app.test_client()
    _register(sara, "sara@example.com")
    blocked = sara.post("/api/analysis/calculate", json={"change_percent": 10})
    assert blocked.status_code == 400
    assert blocked.get_json()["error"] == (
        "Save your monthly expenses before calculating the impact."
    )

    _save_expenses(sara, transport=1000, food=1000, fuel=1000)
    # 1000 x (10/100 x 0.30) = 30; food 1000 x 0.02 = 20; fuel 1000 x 0.10 = 100
    own = sara.post("/api/analysis/calculate", json={"change_percent": 10})
    assert own.status_code == 200
    assert own.get_json() == {
        "transport_impact": 30,
        "food_impact": 20,
        "fuel_impact": 100,
        "total_impact": 150,
        "severity": "Low",
        "weight_source": {"transport": "default", "food": "default"},
        "weight_confidence": {"transport": None, "food": None},
        "transport_factor": "0.3",
        "food_factor": "0.2",
    }
    ali = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert ali.get_json()["total_impact"] == 1200


def test_calculate_requires_login(client):
    response = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required."}

    _register(client, "ali@example.com")
    assert client.post("/api/logout").status_code == 200
    assert (
        client.post("/api/analysis/calculate", json={"change_percent": 10}).status_code
        == 401
    )


def test_invalid_change_percent_returns_no_impact(client, app):
    """A missing or non-numeric change does not return impacts or save a row."""
    _register(client, "ali@example.com")
    _save_expenses(client, transport=10000, food=20000, fuel=5000)

    missing = client.post("/api/analysis/calculate", json={})
    assert missing.status_code == 400
    assert missing.get_json() == {"error": "change_percent is required."}
    assert "total_impact" not in missing.get_json()

    for value in ("", "   ", None, "abc", True):
        response = client.post(
            "/api/analysis/calculate",
            json={"change_percent": value},
        )
        assert response.status_code == 400, value
        assert "total_impact" not in response.get_json()
        assert "impact" not in response.get_json()["error"]

    assert _analysis_count(app) == 0
