"""PS-2 monthly expenses.

Positive amounts can be saved and updated. Empty, missing, non-numeric,
zero, and negative values name the field and leave the database unchanged.
Saved amounts are still there after the user logs in again, and only on
that user's own row.
"""

from decimal import Decimal

from app.models import Expense

_PASSWORD = "secret12"
_FIELDS = ("salary", "food_cost", "transport_cost", "fuel_cost")
_SAVED = {
    "salary": "80000.00",
    "food_cost": "20000.00",
    "transport_cost": "5000.50",
    "fuel_cost": "4000.00",
}


def _register(client, email):
    response = client.post(
        "/api/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201
    return response


def _login(client, email):
    response = client.post(
        "/api/login",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 200
    return response


def _expense_count(app):
    with app.app_context():
        return Expense.query.count()


def _body(field, value, omit=False):
    payload = {
        "salary": 80000,
        "food_cost": 20000,
        "transport_cost": "5000.50",
        "fuel_cost": 4000,
    }
    if omit:
        payload.pop(field)
    else:
        payload[field] = value
    return payload


def test_positive_numbers_are_saved_and_updated(client, app):
    """salary, food_cost, transport_cost, and fuel_cost accept positive numbers."""
    _register(client, "ali@example.com")
    assert client.get("/api/expenses").get_json() == {"expenses": None}

    created = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": 20000,
            "transport_cost": "5000.50",
            "fuel_cost": 4000,
        },
    )
    assert created.status_code == 200
    assert created.get_json() == {"expenses": _SAVED}
    assert client.get("/api/expenses").get_json() == {"expenses": _SAVED}

    updated = {
        "salary": "90000.25",
        "food_cost": "0.01",
        "transport_cost": 6000,
        "fuel_cost": 4500.5,
    }
    response = client.put("/api/expenses", json=updated)
    assert response.status_code == 200
    assert response.get_json()["expenses"] == {
        "salary": "90000.25",
        "food_cost": "0.01",
        "transport_cost": "6000.00",
        "fuel_cost": "4500.50",
    }
    assert _expense_count(app) == 1


def test_invalid_values_name_the_field_and_save_nothing(client, app):
    """A bad amount names that field and does not create or change a row."""
    _register(client, "ali@example.com")

    cases = [
        ("missing", None, True, "is required."),
        ("empty", "", False, "is required."),
        ("blank", "   ", False, "is required."),
        ("null", None, False, "is required."),
        ("non-numeric", "abc", False, "must be a positive number."),
        ("zero", 0, False, "must be a positive number."),
        ("zero-decimal", 0.0, False, "must be a positive number."),
        ("zero-text", "0", False, "must be a positive number."),
        ("negative", -5, False, "must be a positive number."),
        ("negative-text", "-2.50", False, "must be a positive number."),
    ]

    for field in _FIELDS:
        for name, value, omit, ending in cases:
            response = client.put(
                "/api/expenses",
                json=_body(field, value, omit=omit),
            )
            assert response.status_code == 400, (field, name)
            assert response.get_json()["error"] == f"{field} {ending}", (field, name)
            assert _expense_count(app) == 0, (field, name)
            assert client.get("/api/expenses").get_json() == {"expenses": None}

    not_json = client.put("/api/expenses", json=["salary"])
    assert not_json.status_code == 400
    assert _expense_count(app) == 0

    saved = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": 20000,
            "transport_cost": "5000.50",
            "fuel_cost": 4000,
        },
    )
    assert saved.status_code == 200
    snapshot = saved.get_json()

    for field in _FIELDS:
        for name, value, omit, ending in cases:
            response = client.put(
                "/api/expenses",
                json=_body(field, value, omit=omit),
            )
            assert response.status_code == 400, (field, name)
            assert response.get_json()["error"] == f"{field} {ending}", (field, name)
            assert client.get("/api/expenses").get_json() == snapshot
            assert _expense_count(app) == 1


def test_saved_expenses_return_after_login(client, app):
    """GET /api/expenses returns the saved row after a fresh login."""
    _register(client, "ali@example.com")
    saved = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": 20000,
            "transport_cost": "5000.50",
            "fuel_cost": 4000,
        },
    )
    assert saved.status_code == 200
    assert client.post("/api/logout").status_code == 200

    again = app.test_client()
    _login(again, "ali@example.com")
    assert again.get("/api/expenses").get_json() == {"expenses": _SAVED}


def test_expenses_require_login(client, app):
    """Both expense routes return 401 when nobody is logged in."""
    assert client.get("/api/expenses").status_code == 401
    assert client.get("/api/expenses").get_json()["error"] == "Login required."

    rejected = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": 20000,
            "transport_cost": 5000,
            "fuel_cost": 4000,
        },
    )
    assert rejected.status_code == 401
    assert rejected.get_json()["error"] == "Login required."
    assert _expense_count(app) == 0

    _register(client, "ali@example.com")
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/expenses").status_code == 401
    assert client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": 20000,
            "transport_cost": 5000,
            "fuel_cost": 4000,
        },
    ).status_code == 401
    assert _expense_count(app) == 0


def test_user_can_only_access_own_expenses(client, app):
    """One user cannot read or replace another user's expense row."""
    registered = _register(client, "ali@example.com")
    ali_id = registered.get_json()["user"]["id"]
    ali_saved = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "food_cost": 20000,
            "transport_cost": "5000.50",
            "fuel_cost": 4000,
        },
    )
    assert ali_saved.status_code == 200

    sara = app.test_client()
    sara_registered = _register(sara, "sara@example.com")
    sara_id = sara_registered.get_json()["user"]["id"]
    assert sara.get("/api/expenses").get_json() == {"expenses": None}

    sara_saved = sara.put(
        "/api/expenses",
        json={
            "user_id": ali_id,
            "salary": 1000,
            "food_cost": 200,
            "transport_cost": 300,
            "fuel_cost": 400,
        },
    )
    assert sara_saved.status_code == 200
    assert sara_saved.get_json()["expenses"]["salary"] == "1000.00"
    assert client.get("/api/expenses").get_json() == {"expenses": _SAVED}
    assert sara.get("/api/expenses").get_json()["expenses"]["salary"] == "1000.00"

    with app.app_context():
        assert Expense.query.count() == 2
        ali = Expense.query.filter_by(user_id=ali_id).one()
        sara_row = Expense.query.filter_by(user_id=sara_id).one()
        assert Decimal(ali.salary) == Decimal("80000.00")
        assert Decimal(sara_row.salary) == Decimal("1000.00")
