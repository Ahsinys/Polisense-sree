"""Read a pasted headline. Nothing is saved.

The JSON body used here is headline only. Salary and expense figures are
not read, even if a client sends them.
"""

from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, jsonify, request, session

from app import db
from app.models import PetrolPrice, User
from app.nlp.extractor import ModelNotAvailable, extract_policy, model_error
from app.petrol import rupees_to_change_percent

headline_bp = Blueprint("headline", __name__)

_TWOPLACES = Decimal("0.01")
_LOGIN_REQUIRED = "Login required."
_MAX_CHARS = 500
_NO_PRICE = (
    "No petrol price is stored yet, so the rupee change was not converted "
    "to a percent."
)
_PERCENT_NOTE = (
    "The headline states a percent, so no stored petrol price was used."
)


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _latest_petrol_price():
    """Newest effective_date, then newest id.

    This is the same stored price the manual rupee conversion uses.
    A headline date is not used to pick the row.
    """
    return (
        PetrolPrice.query.order_by(
            PetrolPrice.effective_date.desc(),
            PetrolPrice.id.desc(),
        ).first()
    )


def _percent_text(value):
    amount = Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def _with_percent(reading):
    """Add change_percent for an ok reading. Unclear readings have no number."""
    body = dict(reading)
    body["change_percent"] = None
    body["price_note"] = None
    if reading["status"] != "ok":
        return body

    value = Decimal(str(reading["value"]))
    signed = value if reading["direction"] == "increase" else -value
    if reading["unit"] == "percent":
        body["change_percent"] = _percent_text(signed)
        body["price_note"] = _PERCENT_NOTE
        return body

    price = _latest_petrol_price()
    if price is None:
        body["price_note"] = _NO_PRICE
        return body
    try:
        change = rupees_to_change_percent(signed, price.price_per_litre)
    except ValueError:
        body["price_note"] = "The stored petrol price must be a positive number."
        return body
    body["change_percent"] = _percent_text(change)
    body["price_note"] = (
        "Converted with the latest stored petrol price of "
        f"{_percent_text(price.price_per_litre)} rupees per litre "
        f"effective {price.effective_date.isoformat()} "
        "(newest effective date, then newest id)."
    )
    return body


@headline_bp.post("/api/headline")
def read_headline():
    if _current_user() is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    headline = data.get("headline")
    if not isinstance(headline, str) or headline.strip() == "":
        return _error("headline is required.", 400)
    headline = headline.strip()
    if len(headline) > _MAX_CHARS:
        return _error("headline must be 500 characters or fewer.", 400)

    problem = model_error()
    if problem:
        return _error(problem, 503)

    try:
        reading = extract_policy(headline)
    except ModelNotAvailable as error:
        return _error(str(error), 503)

    return jsonify(_with_percent(reading))
