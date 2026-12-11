"""PS-10 admin CSV import.

Valid petrol and CPI rows are saved, and a repeated date or month updates
the existing row. Bad rows are listed and skipped. Only an admin may call
the route.
"""

import io
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.models import CpiData, PetrolPrice, User
from scripts.make_admin import promote_to_admin

_PASSWORD = "secret12"
_SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def _register(client, email):
    response = client.post(
        "/api/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201


def _admin(client, email="admin@example.com"):
    _register(client, email)
    ok, message = promote_to_admin(email)
    assert ok, message


def _upload(client, kind, filename, content):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post(
        "/api/admin/import",
        data={
            "type": kind,
            "file": (io.BytesIO(content), filename),
        },
    )


def test_valid_petrol_and_cpi_rows_are_saved_and_updated(client):
    """New rows are inserted. The same date or month updates that row."""
    _admin(client)
    petrol = (_SAMPLE_DIR / "petrol_prices.csv").read_bytes()
    created = _upload(client, "petrol", "petrol_prices.csv", petrol)
    assert created.status_code == 200
    assert created.get_json() == {
        "saved_count": 4,
        "rejected_count": 0,
        "rejected": [],
    }
    stored = PetrolPrice.query.filter_by(effective_date=date(2025, 6, 1)).one()
    assert stored.price_per_litre == Decimal("250.00")

    updated = _upload(
        client,
        "petrol",
        "update.csv",
        "effective_date,price_per_litre\n2025-06-01,249.50\n2025-06-01,248.00\n",
    )
    assert updated.status_code == 200
    assert updated.get_json()["saved_count"] == 2
    assert updated.get_json()["rejected_count"] == 0
    assert PetrolPrice.query.filter_by(effective_date=date(2025, 6, 1)).count() == 1
    assert PetrolPrice.query.filter_by(effective_date=date(2025, 6, 1)).one().price_per_litre == Decimal(
        "248.00"
    )

    cpi = (_SAMPLE_DIR / "cpi.csv").read_bytes()
    imported = _upload(client, "cpi", "cpi.csv", cpi)
    assert imported.status_code == 200
    assert imported.get_json()["saved_count"] == 3
    january = CpiData.query.filter_by(month=date(2025, 1, 1)).one()
    assert january.transport_index == Decimal("180.20")
    assert january.food_index == Decimal("195.40")

    again = _upload(
        client,
        "cpi",
        "cpi.csv",
        "month,transport_index,food_index\n2025-01,190.00,200.00\n",
    )
    assert again.get_json()["saved_count"] == 1
    refreshed = CpiData.query.filter_by(month=date(2025, 1, 1)).one()
    assert refreshed.transport_index == Decimal("190.00")
    assert refreshed.food_index == Decimal("200.00")
    assert CpiData.query.filter_by(month=date(2025, 1, 1)).count() == 1


def test_bad_rows_are_reported_and_good_rows_are_saved(client):
    """Each bad row names its file line. Valid lines in that file are stored."""
    _admin(client)
    content = (_SAMPLE_DIR / "petrol_prices_with_errors.csv").read_bytes()
    response = _upload(client, "petrol", "petrol_prices_with_errors.csv", content)
    assert response.status_code == 200
    body = response.get_json()
    assert body["saved_count"] == 2
    assert body["rejected_count"] == 7
    reasons = {item["row"]: item["reason"] for item in body["rejected"]}
    assert reasons[3] == "effective_date must be a date in YYYY-MM-DD form."
    assert reasons[4] == "effective_date must be a date in YYYY-MM-DD form."
    assert reasons[5] == "price_per_litre must be a positive number."
    assert reasons[6] == "price_per_litre must be a positive number."
    assert reasons[7] == "price_per_litre must be a positive number."
    assert reasons[8] == "price_per_litre is required."
    assert reasons[9] == "effective_date is required."

    assert PetrolPrice.query.filter_by(effective_date=date(2025, 1, 15)).count() == 1
    assert PetrolPrice.query.filter_by(effective_date=date(2025, 8, 1)).one().price_per_litre == Decimal(
        "248.75"
    )
    assert PetrolPrice.query.count() == 2


def test_cpi_bad_rows_are_rejected_without_dropping_good_rows(client):
    _admin(client)
    response = _upload(
        client,
        "cpi",
        "cpi.csv",
        "\n".join(
            [
                "month,transport_index,food_index",
                "2025-01,180.00,190.00",
                "2025-13,180.00,190.00",
                "2025-02,0,190.00",
                "2025-03,180.00,-1",
                "2025-04,abc,190.00",
                "2025-05,,190.00",
            ]
        ),
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["saved_count"] == 1
    assert body["rejected_count"] == 5
    assert CpiData.query.filter_by(month=date(2025, 1, 1)).count() == 1
    assert CpiData.query.count() == 1


def test_import_requires_an_admin(client, app):
    """401 when logged out, 403 when the account is not an admin."""
    anonymous = _upload(
        client,
        "petrol",
        "petrol_prices.csv",
        "effective_date,price_per_litre\n2025-01-01,250.00\n",
    )
    assert anonymous.status_code == 401
    assert anonymous.get_json() == {"error": "Login required."}

    _register(client, "ali@example.com")
    forbidden = _upload(
        client,
        "petrol",
        "petrol_prices.csv",
        "effective_date,price_per_litre\n2025-01-01,250.00\n",
    )
    assert forbidden.status_code == 403
    assert forbidden.get_json() == {"error": "Admin access is required."}
    assert PetrolPrice.query.count() == 0

    assert client.post("/api/logout").status_code == 200
    after_logout = _upload(
        client,
        "petrol",
        "petrol_prices.csv",
        "effective_date,price_per_litre\n2025-01-01,250.00\n",
    )
    assert after_logout.status_code == 401
    with app.app_context():
        assert User.query.filter_by(email="ali@example.com").one().role == "user"


def test_wrong_type_and_bad_files_are_rejected(client):
    """A bad upload is one error, and it does not write any rows."""
    _admin(client)
    wrong_type = _upload(
        client,
        "budget",
        "petrol_prices.csv",
        "effective_date,price_per_litre\n2025-01-01,250.00\n",
    )
    assert wrong_type.status_code == 400
    assert wrong_type.get_json() == {"error": "type must be petrol or cpi."}

    missing_columns = _upload(
        client,
        "petrol",
        "prices.csv",
        "date,amount\n2025-01-01,250.00\n",
    )
    assert missing_columns.status_code == 400
    assert missing_columns.get_json() == {
        "error": "The CSV is missing columns: effective_date, price_per_litre."
    }

    wrong_extension = _upload(
        client,
        "petrol",
        "prices.txt",
        "effective_date,price_per_litre\n2025-01-01,250.00\n",
    )
    assert wrong_extension.status_code == 400
    assert wrong_extension.get_json() == {"error": "The file must be a .csv file."}

    too_big = _upload(client, "petrol", "huge.csv", b"a" * (2 * 1024 * 1024 + 1))
    assert too_big.status_code == 400
    assert too_big.get_json() == {"error": "The file must be 2 MB or smaller."}
    assert PetrolPrice.query.count() == 0


def test_make_admin_promotes_the_named_account(client):
    _register(client, "Ali@Example.com")
    ok, message = promote_to_admin("ALI@example.com")
    assert ok
    assert message == "ali@example.com is now an admin."
    user = User.query.filter_by(email="ali@example.com").one()
    assert user.role == "admin"

    missing_ok, missing_message = promote_to_admin("nobody@example.com")
    assert missing_ok is False
    assert "nobody@example.com" in missing_message
