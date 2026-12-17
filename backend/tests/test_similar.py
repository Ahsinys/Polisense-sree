"""PS-16 similar past petrol change."""

from datetime import date
from decimal import Decimal

from app import db
from app.models import CpiData, PetrolPrice
from app.similar import find_similar_change

_PASSWORD = "secret12"


def _series():
    """Petrol rises: Jan->Feb +10, Feb->Mar +4, Mar->Apr +12 (later +12)."""
    petrol = {
        "2020-01": Decimal("100"),
        "2020-02": Decimal("110"),
        "2020-03": Decimal("114.4"),
        "2020-04": Decimal("128.128"),
    }
    cpi = {
        "2020-01": {"transport": Decimal("100"), "food": Decimal("100")},
        "2020-02": {"transport": Decimal("103"), "food": Decimal("101")},
        "2020-03": {"transport": Decimal("104"), "food": Decimal("102")},
        "2020-04": {"transport": Decimal("108"), "food": Decimal("103")},
    }
    return petrol, cpi


def test_nearest_same_sign_change_is_chosen():
    petrol, cpi = _series()
    # Target +9 is closer to Feb's +10 than to Apr's +12 or Mar's +4.
    result = find_similar_change(9, petrol, cpi, earliest_month="2020-01")
    assert result["found"] is True
    assert result["month"] == "2020-02"
    assert result["petrol_change_pct"] == "10.00"


def test_opposite_sign_is_never_chosen():
    petrol, cpi = _series()
    result = find_similar_change(-9, petrol, cpi, earliest_month="2020-01")
    assert result["found"] is False
    assert result["message"] == "No similar past change in the data"


def test_outside_tolerance_gives_not_found():
    petrol, cpi = _series()
    # Tolerance for 50 is max(2, 0.25*50) = 12.5; nearest +10 is too far.
    result = find_similar_change(50, petrol, cpi, earliest_month="2020-01")
    assert result["found"] is False


def test_tie_picks_the_most_recent_month():
    petrol = {
        "2020-01": Decimal("100"),
        "2020-02": Decimal("110"),
        "2020-03": Decimal("114.4"),
        "2020-04": Decimal("125.84"),
    }
    cpi = {
        "2020-01": {"transport": Decimal("100"), "food": Decimal("100")},
        "2020-02": {"transport": Decimal("103"), "food": Decimal("101")},
        "2020-03": {"transport": Decimal("104"), "food": Decimal("102")},
        "2020-04": {"transport": Decimal("108"), "food": Decimal("103")},
    }
    # Exact +10 matches Feb and Apr; Apr is more recent.
    result = find_similar_change(10, petrol, cpi, earliest_month="2020-01")
    assert result["found"] is True
    assert result["month"] == "2020-04"
    assert result["petrol_change_pct"] == "10.00"


def test_missing_month_is_not_bridged():
    petrol = {
        "2020-01": Decimal("100"),
        "2020-02": Decimal("110"),
        "2020-04": Decimal("121"),
        "2020-05": Decimal("133.1"),
    }
    cpi = {
        "2020-01": {"transport": Decimal("100"), "food": Decimal("100")},
        "2020-02": {"transport": Decimal("101"), "food": Decimal("101")},
        "2020-04": {"transport": Decimal("102"), "food": Decimal("102")},
        "2020-05": {"transport": Decimal("103"), "food": Decimal("103")},
    }
    # Feb->Apr is +10 but not consecutive; only Jan->Feb (+10) and Apr->May (+10).
    result = find_similar_change(10, petrol, cpi, earliest_month="2020-01")
    assert result["found"] is True
    assert result["month"] == "2020-05"


def test_months_before_earliest_are_ignored():
    petrol = {
        "2019-05": Decimal("100"),
        "2019-06": Decimal("120"),
        "2020-01": Decimal("100"),
        "2020-02": Decimal("105"),
    }
    cpi = {
        "2019-05": {"transport": Decimal("100"), "food": Decimal("100")},
        "2019-06": {"transport": Decimal("110"), "food": Decimal("110")},
        "2020-01": {"transport": Decimal("100"), "food": Decimal("100")},
        "2020-02": {"transport": Decimal("102"), "food": Decimal("101")},
    }
    # May->Jun 2019 is +20 but before earliest_month default 2019-07.
    result = find_similar_change(20, petrol, cpi)
    assert result["found"] is False


def test_empty_data_gives_not_found():
    result = find_similar_change(5, {}, {})
    assert result["found"] is False
    assert result["message"] == "No similar past change in the data"


def test_zero_change_gives_not_found():
    petrol, cpi = _series()
    result = find_similar_change(0, petrol, cpi, earliest_month="2020-01")
    assert result["found"] is False


def test_route_requires_login(client):
    response = client.post("/api/analysis/similar", json={"change_percent": 5})
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required."}


def test_route_returns_found_on_seeded_rows(client, app):
    registered = client.post(
        "/api/register",
        json={"email": "similar@example.com", "password": _PASSWORD},
    )
    assert registered.status_code == 201

    with app.app_context():
        db.session.add_all(
            [
                PetrolPrice(effective_date=date(2020, 1, 1), price_per_litre=Decimal("100.00")),
                PetrolPrice(effective_date=date(2020, 2, 1), price_per_litre=Decimal("110.00")),
                CpiData(
                    month=date(2020, 1, 1),
                    transport_index=Decimal("100.00"),
                    food_index=Decimal("100.00"),
                ),
                CpiData(
                    month=date(2020, 2, 1),
                    transport_index=Decimal("103.00"),
                    food_index=Decimal("101.00"),
                ),
            ]
        )
        db.session.commit()

    response = client.post("/api/analysis/similar", json={"change_percent": 10})
    assert response.status_code == 200
    body = response.get_json()
    assert body["found"] is True
    assert body["month"] == "2020-02"
    assert body["petrol_change_pct"] == "10.00"
    assert body["transport_cpi_change_pct"] == "3.00"
    assert body["food_cpi_change_pct"] == "1.00"


def test_route_bad_input_matches_calculate(client):
    registered = client.post(
        "/api/register",
        json={"email": "similar.bad@example.com", "password": _PASSWORD},
    )
    assert registered.status_code == 201

    similar = client.post("/api/analysis/similar", json={})
    calculate = client.post("/api/analysis/calculate", json={})
    assert similar.status_code == 400
    assert calculate.status_code == 400
    assert similar.get_json() == calculate.get_json()
    assert similar.get_json() == {"error": "change_percent is required."}

    similar_bad = client.post(
        "/api/analysis/similar", json={"change_percent": "not-a-number"}
    )
    calculate_bad = client.post(
        "/api/analysis/calculate", json={"change_percent": "not-a-number"}
    )
    assert similar_bad.status_code == calculate_bad.status_code == 400
    assert similar_bad.get_json() == calculate_bad.get_json()
