"""Save, list, and delete the logged-in user's analyses."""

import math
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, jsonify, request, session

from app import db
from app.models import Analysis, User

analyses_bp = Blueprint("analyses", __name__)

_LOGIN_REQUIRED = "Login required."
_NOT_FOUND = "No analysis was found."
_SEVERITIES = ("Low", "Medium", "High")
_TWOPLACES = Decimal("0.01")
_PERCENT_LIMIT = Decimal("9999.99")
_IMPACT_LIMIT = Decimal("9999999999.99")
_IMPACT_FIELDS = (
    "transport_impact",
    "food_impact",
    "fuel_impact",
    "total_impact",
)


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _money_text(value):
    amount = Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def _iso(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _public_analysis(row):
    return {
        "id": row.id,
        "created_at": _iso(row.created_at),
        "change_percent": _money_text(row.change_percent),
        "transport_impact": _money_text(row.transport_impact),
        "food_impact": _money_text(row.food_impact),
        "fuel_impact": _money_text(row.fuel_impact),
        "total_impact": _money_text(row.total_impact),
        "severity": row.severity,
    }


def _parse_number(value, field, limit):
    if field not in ("severity",) and value is None:
        return None, f"{field} is required."
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None, f"{field} is required."
        try:
            number = Decimal(text)
        except InvalidOperation:
            return None, f"{field} must be a number."
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"{field} must be a number."
    elif isinstance(value, float):
        if not math.isfinite(value):
            return None, f"{field} must be a number."
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            return None, f"{field} must be a number."
    else:
        number = Decimal(value)

    if not number.is_finite():
        return None, f"{field} must be a number."
    amount = number.quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    if abs(amount) > limit:
        return None, f"{field} must be a number."
    return amount, None


def _parse_analysis(data):
    if "change_percent" not in data:
        return None, "change_percent is required."
    change_percent, message = _parse_number(data.get("change_percent"), "change_percent", _PERCENT_LIMIT)
    if message:
        return None, message

    impacts = {}
    for field in _IMPACT_FIELDS:
        if field not in data:
            return None, f"{field} is required."
        amount, message = _parse_number(data.get(field), field, _IMPACT_LIMIT)
        if message:
            return None, message
        impacts[field] = amount

    if "severity" not in data or data.get("severity") is None or data.get("severity") == "":
        return None, "severity is required."
    severity = data.get("severity")
    if not isinstance(severity, str) or severity not in _SEVERITIES:
        return None, "severity must be Low, Medium, or High."

    return {
        "change_percent": change_percent,
        "severity": severity,
        **impacts,
    }, None


@analyses_bp.post("/api/analyses")
def save_analysis():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    parsed, message = _parse_analysis(data)
    if message:
        return _error(message, 400)

    row = Analysis(user_id=user.id, created_at=datetime.now(timezone.utc), **parsed)
    db.session.add(row)
    db.session.commit()
    return jsonify(analysis=_public_analysis(row)), 201


@analyses_bp.get("/api/analyses")
def list_analyses():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    rows = (
        Analysis.query.filter_by(user_id=user.id)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .all()
    )
    return jsonify(analyses=[_public_analysis(row) for row in rows])


@analyses_bp.delete("/api/analyses/<int:analysis_id>")
def delete_analysis(analysis_id):
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    row = db.session.get(Analysis, analysis_id)
    if row is None or row.user_id != user.id:
        return _error(_NOT_FOUND, 404)

    db.session.delete(row)
    db.session.commit()
    return jsonify(status="ok")
