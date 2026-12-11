"""Turn a manual petrol price change into a percent."""

import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, jsonify, request, session

from app import db
from app.models import PetrolPrice, User
from app.petrol import rupees_to_change_percent

petrol_bp = Blueprint("petrol", __name__)

_TWOPLACES = Decimal("0.01")
_LOGIN_REQUIRED = "Login required."
_NO_PRICE = "No petrol price is stored yet."


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _latest_petrol_price():
    """The PetrolPrice with the newest effective date, then the newest id."""
    return (
        PetrolPrice.query.order_by(
            PetrolPrice.effective_date.desc(),
            PetrolPrice.id.desc(),
        ).first()
    )


def _percent_text(value):
    amount = Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def _parse_mode(data):
    mode = data.get("mode") if "mode" in data else None
    if mode is None or (isinstance(mode, str) and mode.strip() == ""):
        return None, "mode is required."
    if not isinstance(mode, str):
        return None, "mode must be percent or rupees."
    mode = mode.strip().lower()
    if mode not in ("percent", "rupees"):
        return None, "mode must be percent or rupees."
    return mode, None


def _parse_value(data):
    """Read value. Empty or missing is required; anything non-numeric is rejected.

    Zero is rejected as well. Positive and negative numbers are kept.
    """
    if "value" not in data or data["value"] is None:
        return None, "value is required."
    value = data["value"]
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None, "value is required."
        try:
            number = Decimal(text)
        except InvalidOperation:
            return None, "value must be a number."
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, "value must be a number."
    elif isinstance(value, float):
        if not math.isfinite(value):
            return None, "value must be a number."
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            return None, "value must be a number."
    else:
        number = Decimal(value)

    if not number.is_finite():
        return None, "value must be a number."
    if number == 0:
        return None, "value must not be zero."
    return number, None


@petrol_bp.post("/api/petrol-change")
def petrol_change():
    if _current_user() is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    mode, message = _parse_mode(data)
    if message:
        return _error(message, 400)
    value, message = _parse_value(data)
    if message:
        return _error(message, 400)

    if mode == "rupees":
        price = _latest_petrol_price()
        if price is None:
            return _error(_NO_PRICE, 400)
        try:
            change = rupees_to_change_percent(value, price.price_per_litre)
        except ValueError:
            return _error("The stored petrol price must be a positive number.", 400)
    else:
        change = value

    return jsonify(mode=mode, change_percent=_percent_text(change))
