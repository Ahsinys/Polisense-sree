"""Calculate the rupee impact for the logged-in user. Nothing is saved."""

import math
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request, session

from app import db
from app.calculator import calculate_rupee_impact
from app.models import Expense, User
from app.settings import (
    SEVERITY_HIGH_LIMIT,
    SEVERITY_LOW_LIMIT,
    SEVERITY_MEDIUM_LIMIT,
)
from app.severity import severity_label
from app.weights import get_weights

analysis_bp = Blueprint("analysis", __name__)

_LOGIN_REQUIRED = "Login required."
_NO_EXPENSES = "Save your monthly expenses before calculating the impact."


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _own_expense(user):
    return (
        Expense.query.filter_by(user_id=user.id)
        .order_by(Expense.id.desc())
        .first()
    )


def _parse_change_percent(data):
    if "change_percent" not in data or data["change_percent"] is None:
        return None, "change_percent is required."
    value = data["change_percent"]
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None, "change_percent is required."
        try:
            number = Decimal(text)
        except InvalidOperation:
            return None, "change_percent must be a number."
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, "change_percent must be a number."
    elif isinstance(value, float):
        if not math.isfinite(value):
            return None, "change_percent must be a number."
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            return None, "change_percent must be a number."
    else:
        number = Decimal(value)
    if not number.is_finite():
        return None, "change_percent must be a number."
    return number, None


@analysis_bp.post("/api/analysis/calculate")
def calculate():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    change_percent, message = _parse_change_percent(data)
    if message:
        return _error(message, 400)

    expense = _own_expense(user)
    if expense is None:
        return _error(_NO_EXPENSES, 400)

    transport_factor, food_factor, weight_info = get_weights()
    impact = calculate_rupee_impact(
        expense.transport_cost,
        expense.food_cost,
        expense.fuel_cost,
        change_percent,
        transport_factor=transport_factor,
        food_factor=food_factor,
    )
    impact["severity"] = severity_label(
        impact["total_impact"],
        expense.salary,
        limits=(SEVERITY_LOW_LIMIT, SEVERITY_MEDIUM_LIMIT, SEVERITY_HIGH_LIMIT),
    )
    impact["weight_source"] = {
        "transport": weight_info["transport"]["source"],
        "food": weight_info["food"]["source"],
    }
    impact["weight_confidence"] = {
        "transport": weight_info["transport"]["confidence"],
        "food": weight_info["food"]["confidence"],
    }
    impact["transport_factor"] = format(Decimal(transport_factor), "f")
    impact["food_factor"] = format(Decimal(food_factor), "f")
    return jsonify(impact)
