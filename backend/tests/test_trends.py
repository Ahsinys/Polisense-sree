"""PS-8 petrol and CPI trends.

Logged-in users can read stored rows in date order. Optional from and to
bounds accept YYYY-MM-DD or YYYY-MM and are inclusive.
"""

from datetime import date

from app import db
from app.models import CpiData, PetrolPrice

_PASSWORD = "secret12"


def _register(client):
    response = client.post(
        "/api/register",
        json={"email": "ali@example.com", "password": _PASSWORD},
    )
    assert response.status_code == 201


def _seed(app):
    with app.app_context():
        db.session.add_all(
            [
                PetrolPrice(effective_date=date(2025, 3, 15), price_per_litre="255.50"),
                PetrolPrice(effective_date=date(2025, 1, 31), price_per_litre="265.61"),
                PetrolPrice(effective_date=date(2025, 2, 28), price_per_litre="270.00"),
                CpiData(month=date(2025, 4, 1), transport_index="183.00", food_index="198.00"),
                CpiData(month=date(2025, 1, 1), transport_index="180.20", food_index="195.40"),
                CpiData(month=date(2025, 2, 1), transport_index="181.00", food_index="196.10"),
            ]
        )
        db.session.commit()


def test_trends_require_login(client):
    """Both trend routes return 401 when nobody is logged in."""
    petrol = client.get("/api/trends/petrol")
    cpi = client.get("/api/trends/cpi")
    assert petrol.status_code == 401
    assert cpi.status_code == 401
    assert petrol.get_json()["error"] == "Login required."
    assert cpi.get_json()["error"] == "Login required."


def test_rows_are_returned_in_date_order(client, app):
    """Stored petrol and CPI rows come back from earliest to latest."""
    _register(client)
    _seed(app)

    petrol = client.get("/api/trends/petrol")
    assert petrol.status_code == 200
    assert petrol.get_json()["prices"] == [
        {"effective_date": "2025-01-31", "price_per_litre": "265.61"},
        {"effective_date": "2025-02-28", "price_per_litre": "270.00"},
        {"effective_date": "2025-03-15", "price_per_litre": "255.50"},
    ]

    cpi = client.get("/api/trends/cpi")
    assert cpi.status_code == 200
    assert cpi.get_json()["cpi"] == [
        {"month": "2025-01-01", "transport_index": "180.20", "food_index": "195.40"},
        {"month": "2025-02-01", "transport_index": "181.00", "food_index": "196.10"},
        {"month": "2025-04-01", "transport_index": "183.00", "food_index": "198.00"},
    ]


def test_date_range_filters_petrol_and_cpi(client, app):
    """YYYY-MM-DD and YYYY-MM bounds keep only rows inside the range."""
    _register(client)
    _seed(app)

    by_day = client.get("/api/trends/petrol?from=2025-02-01&to=2025-02-28")
    assert by_day.status_code == 200
    assert [row["effective_date"] for row in by_day.get_json()["prices"]] == ["2025-02-28"]

    by_month = client.get("/api/trends/petrol?from=2025-02&to=2025-03")
    assert [row["effective_date"] for row in by_month.get_json()["prices"]] == [
        "2025-02-28",
        "2025-03-15",
    ]

    open_start = client.get("/api/trends/cpi?to=2025-02")
    assert [row["month"] for row in open_start.get_json()["cpi"]] == [
        "2025-01-01",
        "2025-02-01",
    ]

    open_end = client.get("/api/trends/cpi?from=2025-02-01")
    assert [row["month"] for row in open_end.get_json()["cpi"]] == [
        "2025-02-01",
        "2025-04-01",
    ]


def test_bad_ranges_are_rejected(client, app):
    """A bad date or a reversed range is a clear error and reads nothing."""
    _register(client)
    _seed(app)

    cases = [
        ("/api/trends/petrol?from=2025-13", "from must be a date in YYYY-MM-DD or YYYY-MM form."),
        ("/api/trends/petrol?to=yesterday", "to must be a date in YYYY-MM-DD or YYYY-MM form."),
        ("/api/trends/cpi?from=2025-02-31", "from must be a date in YYYY-MM-DD or YYYY-MM form."),
        ("/api/trends/cpi?from=2025-04&to=2025-01", "from must be on or before to."),
    ]
    for path, message in cases:
        response = client.get(path)
        assert response.status_code == 400
        assert response.get_json()["error"] == message

    assert client.get("/api/trends/petrol").get_json()["prices"][0]["effective_date"] == "2025-01-31"


def test_empty_tables_return_empty_lists(client):
    """A logged-in user with no stored rows gets an empty list."""
    _register(client)
    assert client.get("/api/trends/petrol").get_json() == {"prices": []}
    assert client.get("/api/trends/cpi").get_json() == {"cpi": []}
