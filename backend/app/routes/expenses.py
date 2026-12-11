"""Create, update, and read the logged-in user's monthly expenses."""

import math
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, jsonify, request, session

from app import db
from app.models import Expense, User

expenses_bp = Blueprint("expenses", __name__)

_FIELDS = ("salary", "food_cost", "transport_cost", "fuel_cost")
_TWOPLACES = Decimal("0.01")
_MAX_AMOUNT = Decimal("9999999999.99")
_LOGIN_REQUIRED = "Login required."


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _own_expense(user):
    """The logged-in user's expense row, if they have saved one."""
    return (
        Expense.query.filter_by(user_id=user.id)
        .order_by(Expense.id.desc())
        .first()
    )


def _money_text(value):
    amount = Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def _public_expense(expense):
    return {field: _money_text(getattr(expense, field)) for field in _FIELDS}


def _parse_amount(value, field):
    """Accept a positive amount. Any other value names this field in the error."""
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None, f"{field} is required."
        try:
            number = Decimal(text)
        except InvalidOperation:
            return None, f"{field} must be a positive number."
    elif value is None:
        return None, f"{field} is required."
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"{field} must be a positive number."
    elif isinstance(value, float):
        if not math.isfinite(value):
            return None, f"{field} must be a positive number."
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            return None, f"{field} must be a positive number."
    else:
        number = Decimal(value)

    if not number.is_finite():
        return None, f"{field} must be a positive number."

    amount = number.quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    if amount <= 0 or amount > _MAX_AMOUNT:
        return None, f"{field} must be a positive number."
    return amount, None


def _parse_expenses(data):
    parsed = {}
    for field in _FIELDS:
        if field not in data:
            return None, f"{field} is required."
        amount, message = _parse_amount(data[field], field)
        if message:
            return None, message
        parsed[field] = amount
    return parsed, None


@expenses_bp.put("/api/expenses")
def save_expenses():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    parsed, message = _parse_expenses(data)
    if message:
        return _error(message, 400)

    expense = _own_expense(user)
    if expense is None:
        expense = Expense(user_id=user.id, **parsed)
        db.session.add(expense)
    else:
        for field, amount in parsed.items():
            setattr(expense, field, amount)
        expense.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(expenses=_public_expense(expense))


@expenses_bp.get("/api/expenses")
def read_expenses():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    expense = _own_expense(user)
    if expense is None:
        return jsonify(expenses=None)
    return jsonify(expenses=_public_expense(expense))
