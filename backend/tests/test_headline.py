"""PS-11 headline reading.

A labelled CSV is scored in one test. The other tests cover each direction
word, each unclear rule, and the login-only route. Nothing is written.
"""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app import db
from app.models import Analysis, Expense, PetrolPrice
from app.nlp.extractor import extract_policy, load_model, model_error

_PASSWORD = "secret12"
_CSV = Path(__file__).parent / "data" / "headlines.csv"


@pytest.fixture(scope="module", autouse=True)
def _model():
    load_model()
    problem = model_error()
    assert problem is None, problem


def _register(client, email="headline@example.com"):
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


def _matches(got, row):
    if got["status"] != row["expected_status"]:
        return False
    if row["expected_status"] == "unclear":
        return (
            got["value"] is None
            and got["direction"] is None
            and got["unit"] is None
        )
    if got["direction"] != row["expected_direction"]:
        return False
    if got["unit"] != row["expected_unit"]:
        return False
    return Decimal(str(got["value"])) == Decimal(row["expected_value"])


def test_labelled_headlines_accuracy():
    """Every labelled headline matches, and the accuracy is printed."""
    with _CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) >= 40

    failures = []
    for row in rows:
        got = extract_policy(row["headline"])
        if not _matches(got, row):
            failures.append(
                f"{row['headline']!r} -> {got['status']} "
                f"{got['direction']} {got['value']} {got['unit']} "
                f"(expected {row['expected_status']} "
                f"{row['expected_direction']} {row['expected_value']} "
                f"{row['expected_unit']})"
            )
    correct = len(rows) - len(failures)
    accuracy = correct / len(rows)
    print(f"headline accuracy: {correct}/{len(rows)} ({accuracy:.0%})")
    assert failures == []


def test_raised_by_rs_per_litre():
    got = extract_policy("Petrol price raised by Rs 10 per litre")
    assert got["status"] == "ok"
    assert got["fuel"] == "petrol"
    assert got["direction"] == "increase"
    assert got["value"] == 10
    assert got["unit"] == "rupees_per_litre"
    assert got["confidence"] == 0.93
    assert 0 <= got["confidence"] <= 1


def test_cuts_rs5_without_a_space():
    got = extract_policy("Govt cuts petrol price by Rs5")
    assert got["direction"] == "decrease"
    assert got["value"] == 5
    assert got["unit"] == "rupees_per_litre"


def test_percent_up():
    got = extract_policy("Petrol up 4%")
    assert got["direction"] == "increase"
    assert got["value"] == 4
    assert got["unit"] == "percent"
    assert got["confidence"] == 0.91


def test_from_to_difference_is_the_value():
    got = extract_policy("petrol price increased to Rs 280 from Rs 270")
    assert got["status"] == "ok"
    assert got["direction"] == "increase"
    assert got["value"] == 10
    assert got["unit"] == "rupees_per_litre"
    assert got["confidence"] == 0.86


@pytest.mark.parametrize(
    "headline,direction",
    [
        ("Petrol price hike of Rs 8 per litre", "increase"),
        ("Petrol prices jump by Rs 8 per litre", "increase"),
        ("Petrol price surge of Rs 8 per litre", "increase"),
        ("Petrol price rise of Rs 8 per litre", "increase"),
        ("Govt drops petrol price by Rs 8", "decrease"),
        ("Petrol price reduced by Rs 8 per litre", "decrease"),
        ("Ogra slashes petrol price by Rs 8", "decrease"),
        ("Relief of Rs 8 per litre in petrol price", "decrease"),
    ],
)
def test_direction_words(headline, direction):
    got = extract_policy(headline)
    assert got["status"] == "ok"
    assert got["direction"] == direction
    assert got["value"] == 8
    assert got["unit"] == "rupees_per_litre"


def test_unclear_when_no_petrol_or_fuel():
    got = extract_policy("Cricket board names a new captain")
    assert got["status"] == "unclear"
    assert got["value"] is None
    assert got["direction"] is None
    assert got["unit"] is None
    assert "No petrol or fuel price" in got["message"]


def test_unclear_when_amounts_conflict():
    got = extract_policy("Petrol up by Rs 10 and diesel up by Rs 6")
    assert got["status"] == "unclear"
    assert got["value"] is None
    assert "conflicting amounts" in got["message"]


def test_unclear_when_percent_and_rupees_both_appear():
    got = extract_policy("Petrol price increased by 4% or Rs 10 per litre")
    assert got["status"] == "unclear"
    assert got["value"] is None


def test_unclear_when_directions_conflict():
    got = extract_policy("Petrol price hike or cut of Rs 10 awaited")
    assert got["status"] == "unclear"
    assert got["value"] is None
    assert "conflicting directions" in got["message"]


def test_unclear_when_from_to_disagrees_with_the_verb():
    got = extract_policy("Govt cuts petrol price from Rs 270 to Rs 280")
    assert got["status"] == "unclear"
    assert got["value"] is None


@pytest.mark.parametrize(
    "headline",
    [
        "Petrol price may be raised by Rs 10",
        "A petrol price hike is likely by Rs 5",
        "Govt proposed a Rs 8 cut in petrol price",
        "No change in petrol price",
        "Petrol price unchanged at Rs 272",
        "Govt denies a petrol price increase of Rs 10",
    ],
)
def test_unclear_when_the_change_is_not_decided(headline):
    got = extract_policy(headline)
    assert got["status"] == "unclear"
    assert got["value"] is None
    assert got["direction"] is None
    assert got["unit"] is None


@pytest.mark.parametrize(
    "headline,detail",
    [
        ("Diesel price raised by Rs 10 per litre", "diesel"),
        ("LPG price cut by Rs 20", "LPG"),
        ("CNG up 4%", "CNG"),
        ("Electricity tariff raised by Rs 3 per unit", "electricity"),
    ],
)
def test_unclear_for_other_fuels(headline, detail):
    got = extract_policy(headline)
    assert got["status"] == "unclear"
    assert got["value"] is None
    assert detail in got["message"]


def test_unclear_for_tax():
    got = extract_policy("Petrol tax raised by 2%")
    assert got["status"] == "unclear"
    assert got["value"] is None
    assert "tax" in got["message"]


def test_a_level_without_a_direction_is_unclear():
    got = extract_policy("Petrol price is Rs 270 per litre")
    assert got["status"] == "unclear"
    assert got["value"] is None


def test_shared_amount_for_petrol_and_diesel_is_kept():
    got = extract_policy("Petrol and diesel prices raised by Rs 8 per litre")
    assert got["status"] == "ok"
    assert got["fuel"] == "petrol"
    assert got["value"] == 8
    assert got["direction"] == "increase"


def test_effective_date_is_read_when_one_calendar_date_is_present():
    got = extract_policy(
        "Petrol price increased by Rs 4 per litre effective 16 December 2024"
    )
    assert got["status"] == "ok"
    assert got["value"] == 4
    assert got["effective_date"] == "2024-12-16"


def test_may_the_month_is_not_treated_as_uncertain():
    got = extract_policy("Petrol price raised on 1 May 2024 by Rs 10 per litre")
    assert got["status"] == "ok"
    assert got["direction"] == "increase"
    assert got["value"] == 10
    assert got["effective_date"] == "2024-05-01"


def test_two_dates_leave_the_date_empty():
    got = extract_policy(
        "Petrol price raised by Rs 10 per litre on 1 January 2024 "
        "after a note dated 2 February 2024"
    )
    assert got["status"] == "ok"
    assert got["value"] == 10
    assert got["effective_date"] is None


def test_headline_requires_login(client):
    response = client.post(
        "/api/headline",
        json={"headline": "Petrol price raised by Rs 10 per litre"},
    )
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required."}


def test_empty_headline_is_rejected(client):
    _register(client)
    blank = client.post("/api/headline", json={"headline": "   "})
    assert blank.status_code == 400
    assert blank.get_json() == {"error": "headline is required."}
    missing = client.post("/api/headline", json={})
    assert missing.status_code == 400
    assert missing.get_json() == {"error": "headline is required."}


def test_headline_over_500_characters_is_rejected(client):
    _register(client, email="long@example.com")
    response = client.post("/api/headline", json={"headline": "P" * 501})
    assert response.status_code == 400
    assert response.get_json() == {"error": "headline must be 500 characters or fewer."}


def test_rupees_use_the_latest_stored_price(client, app):
    """10 rupees on the newest 250 Rs/litre price is 4 percent, not the older 200."""
    _register(client, email="price@example.com")
    _add_price(app, "2020-01-01", "200.00")
    _add_price(app, "2024-06-01", "250.00")
    response = client.post(
        "/api/headline",
        json={"headline": "Petrol price raised by Rs 10 per litre"},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["unit"] == "rupees_per_litre"
    assert body["value"] == 10
    assert body["change_percent"] == "4.00"
    assert "250.00" in body["price_note"]
    assert "2024-06-01" in body["price_note"]
    assert "newest effective date, then newest id" in body["price_note"]


def test_same_date_uses_the_newest_id(client, app):
    _register(client, email="same-date@example.com")
    _add_price(app, "2024-06-01", "250.00")
    _add_price(app, "2024-06-01", "200.00")
    response = client.post(
        "/api/headline",
        json={"headline": "Petrol price raised by Rs 10 per litre"},
    )
    body = response.get_json()
    assert body["change_percent"] == "5.00"
    assert "200.00" in body["price_note"]


def test_a_decrease_in_rupees_is_a_negative_percent(client, app):
    _register(client, email="down@example.com")
    _add_price(app, "2024-06-01", "250.00")
    response = client.post(
        "/api/headline",
        json={"headline": "Govt cuts petrol price by Rs5"},
    )
    body = response.get_json()
    assert body["direction"] == "decrease"
    assert body["value"] == 5
    assert body["change_percent"] == "-2.00"


def test_percent_headline_does_not_use_a_stored_price(client, app):
    _register(client, email="percent@example.com")
    response = client.post("/api/headline", json={"headline": "Petrol up 4%"})
    assert response.status_code == 200
    body = response.get_json()
    assert body["change_percent"] == "4.00"
    assert body["price_note"] == (
        "The headline states a percent, so no stored petrol price was used."
    )
    with app.app_context():
        assert PetrolPrice.query.count() == 0


def test_rupees_without_a_stored_price_still_return_the_reading(client):
    _register(client, email="noprice@example.com")
    response = client.post(
        "/api/headline",
        json={"headline": "Petrol price raised by Rs 10 per litre"},
    )
    body = response.get_json()
    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["value"] == 10
    assert body["change_percent"] is None
    assert "No petrol price is stored yet" in body["price_note"]


def test_unclear_route_returns_no_number(client):
    _register(client, email="unclear@example.com")
    response = client.post(
        "/api/headline",
        json={"headline": "Diesel price raised by Rs 10 per litre"},
    )
    body = response.get_json()
    assert body["status"] == "unclear"
    assert body["value"] is None
    assert body["change_percent"] is None


def test_nothing_is_saved(client, app):
    _register(client, email="save@example.com")
    _add_price(app, "2024-06-01", "250.00")
    with app.app_context():
        before = (
            PetrolPrice.query.count(),
            Analysis.query.count(),
            Expense.query.count(),
        )
    client.post(
        "/api/headline",
        json={"headline": "Petrol price raised by Rs 10 per litre"},
    )
    with app.app_context():
        after = (
            PetrolPrice.query.count(),
            Analysis.query.count(),
            Expense.query.count(),
        )
    assert after == before


def test_salary_in_the_body_is_ignored(client, app):
    _register(client, email="salary@example.com")
    _add_price(app, "2024-06-01", "250.00")
    response = client.post(
        "/api/headline",
        json={
            "headline": "Petrol up 4%",
            "salary": "99999",
            "food_cost": "40000",
            "transport_cost": "8000",
            "fuel_cost": "12000",
        },
    )
    text = response.get_data(as_text=True)
    assert "99999" not in text
    assert "40000" not in text
    assert response.get_json()["change_percent"] == "4.00"
    with app.app_context():
        assert Expense.query.count() == 0


def test_missing_model_returns_a_clear_error_and_manual_entry_still_works(
    client, monkeypatch
):
    _register(client, email="nomodel@example.com")
    message = (
        "The headline reader is unavailable because the spaCy model "
        "en_core_web_sm is not installed. Enter the petrol change manually."
    )
    monkeypatch.setattr("app.routes.headline.model_error", lambda: message)
    failed = client.post(
        "/api/headline",
        json={"headline": "Petrol price raised by Rs 10 per litre"},
    )
    assert failed.status_code == 503
    assert failed.get_json() == {"error": message}

    manual = client.post(
        "/api/petrol-change",
        json={"mode": "percent", "value": 4},
    )
    assert manual.status_code == 200
    assert manual.get_json()["change_percent"] == "4.00"
