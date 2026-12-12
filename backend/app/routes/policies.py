"""Submit a confirmed headline reading and review it before it is public.

POST /api/policies stores Pending only. Admin routes reuse require_admin
from the CSV import. The public list returns Approved and Corrected rows.
"""

import math
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, jsonify, request, session

from app import db
from app.models import PetrolPrice, PolicyRecord, User
from app.petrol import rupees_to_change_percent
from app.routes.admin import require_admin

policies_bp = Blueprint("policies", __name__)

_TWOPLACES = Decimal("0.01")
_LOGIN_REQUIRED = "Login required."
_NOT_FOUND = "No policy was found."
_NOT_PENDING = "Only a pending record can be reviewed."
_STATES = ("Pending", "Approved", "Corrected", "Rejected")
_DIRECTIONS = ("increase", "decrease")
_UNITS = ("rupees_per_litre", "percent")
_MAX_HEADLINE = 500


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _money(value):
    return format(Decimal(value).quantize(_TWOPLACES, rounding=ROUND_HALF_UP), "f")


def _public_policy(row):
    return {
        "id": row.id,
        "headline_text": row.headline_text,
        "direction": row.direction,
        "value": _money(row.value),
        "unit": row.unit,
        "change_percent": _money(row.change_percent),
        "effective_date": row.effective_date.isoformat() if row.effective_date else None,
        "state": row.state,
        "submitted_by": row.submitted_by,
        "reviewer_id": row.reviewer_id,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _parse_number(value, name):
    if value is None:
        return None, f"{name} is required."
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None, f"{name} is required."
        try:
            number = Decimal(text)
        except InvalidOperation:
            return None, f"{name} must be a number."
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"{name} must be a number."
    elif isinstance(value, float):
        if not math.isfinite(value):
            return None, f"{name} must be a number."
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            return None, f"{name} must be a number."
    else:
        number = Decimal(value)
    if not number.is_finite():
        return None, f"{name} must be a number."
    return number, None


def _parse_direction(value):
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None, "direction is required."
    if not isinstance(value, str):
        return None, "direction must be increase or decrease."
    direction = value.strip().lower()
    if direction not in _DIRECTIONS:
        return None, "direction must be increase or decrease."
    return direction, None


def _parse_unit(value):
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None, "unit is required."
    if not isinstance(value, str):
        return None, "unit must be rupees_per_litre or percent."
    unit = value.strip()
    if unit not in _UNITS:
        return None, "unit must be rupees_per_litre or percent."
    return unit, None


def _parse_headline(value):
    if not isinstance(value, str) or value.strip() == "":
        return None, "headline_text is required."
    text = value.strip()
    if len(text) > _MAX_HEADLINE:
        return None, "headline_text must be 500 characters or fewer."
    return text, None


def _parse_effective_date(data):
    if "effective_date" not in data or data["effective_date"] is None:
        return None, None
    value = data["effective_date"]
    if not isinstance(value, str) or value.strip() == "":
        return None, "effective_date must be a date in YYYY-MM-DD form."
    try:
        return date.fromisoformat(value.strip()), None
    except ValueError:
        return None, "effective_date must be a date in YYYY-MM-DD form."


def _parse_change_percent(value, direction):
    number, message = _parse_number(value, "change_percent")
    if message:
        return None, message
    if number == 0:
        return None, "change_percent must not be zero."
    if direction == "increase" and number < 0:
        return None, "change_percent must be positive for an increase."
    if direction == "decrease" and number > 0:
        return None, "change_percent must be negative for a decrease."
    return number, None


def _latest_petrol_price():
    return (
        PetrolPrice.query.order_by(
            PetrolPrice.effective_date.desc(),
            PetrolPrice.id.desc(),
        ).first()
    )


def _percent_for(direction, value, unit):
    signed = value if direction == "increase" else -value
    if unit == "percent":
        return signed, None
    price = _latest_petrol_price()
    if price is None:
        return None, "No petrol price is stored yet."
    try:
        return rupees_to_change_percent(signed, price.price_per_litre), None
    except ValueError:
        return None, "The stored petrol price must be a positive number."


def _pending_or_error(policy_id):
    row = db.session.get(PolicyRecord, policy_id)
    if row is None:
        return None, _error(_NOT_FOUND, 404)
    if row.state != "Pending":
        return None, _error(_NOT_PENDING, 400)
    return row, None


@policies_bp.post("/api/policies")
def submit_policy():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    headline, message = _parse_headline(data.get("headline_text"))
    if message:
        return _error(message, 400)
    direction, message = _parse_direction(data.get("direction"))
    if message:
        return _error(message, 400)
    value, message = _parse_number(data.get("value"), "value")
    if message:
        return _error(message, 400)
    if value <= 0:
        return _error("value must be a positive number.", 400)
    unit, message = _parse_unit(data.get("unit"))
    if message:
        return _error(message, 400)
    change_percent, message = _parse_change_percent(data.get("change_percent"), direction)
    if message:
        return _error(message, 400)
    effective_date, message = _parse_effective_date(data)
    if message:
        return _error(message, 400)

    row = PolicyRecord(
        headline_text=headline,
        direction=direction,
        value=value,
        unit=unit,
        change_percent=change_percent,
        effective_date=effective_date,
        state="Pending",
        submitted_by=user.id,
        reviewer_id=None,
        reviewed_at=None,
        created_at=datetime.now(timezone.utc),
    )
    db.session.add(row)
    db.session.commit()
    return jsonify(policy=_public_policy(row)), 201


@policies_bp.get("/api/policies/public")
def public_policies():
    if _current_user() is None:
        return _error(_LOGIN_REQUIRED, 401)

    rows = (
        PolicyRecord.query.filter(PolicyRecord.state.in_(("Approved", "Corrected")))
        .order_by(PolicyRecord.created_at.desc(), PolicyRecord.id.desc())
        .all()
    )
    return jsonify(policies=[_public_policy(row) for row in rows])


@policies_bp.get("/api/admin/policies")
def admin_policies():
    _user, error = require_admin()
    if error:
        return error

    state = request.args.get("state")
    if state is None or state.strip() == "":
        return _error("state is required.", 400)
    if state not in _STATES:
        return _error("state must be Pending, Approved, Corrected, or Rejected.", 400)

    rows = (
        PolicyRecord.query.filter_by(state=state)
        .order_by(PolicyRecord.created_at.desc(), PolicyRecord.id.desc())
        .all()
    )
    return jsonify(policies=[_public_policy(row) for row in rows])


@policies_bp.post("/api/admin/policies/<int:policy_id>/approve")
def approve_policy(policy_id):
    admin, error = require_admin()
    if error:
        return error
    row, error = _pending_or_error(policy_id)
    if error:
        return error
    row.state = "Approved"
    row.reviewer_id = admin.id
    row.reviewed_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(policy=_public_policy(row))


@policies_bp.post("/api/admin/policies/<int:policy_id>/correct")
def correct_policy(policy_id):
    admin, error = require_admin()
    if error:
        return error
    row, error = _pending_or_error(policy_id)
    if error:
        return error

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)
    direction, message = _parse_direction(data.get("direction"))
    if message:
        return _error(message, 400)
    value, message = _parse_number(data.get("value"), "value")
    if message:
        return _error(message, 400)
    if value <= 0:
        return _error("value must be a positive number.", 400)
    unit, message = _parse_unit(data.get("unit"))
    if message:
        return _error(message, 400)
    change_percent, message = _percent_for(direction, value, unit)
    if message:
        return _error(message, 400)

    row.direction = direction
    row.value = value
    row.unit = unit
    row.change_percent = change_percent
    row.state = "Corrected"
    row.reviewer_id = admin.id
    row.reviewed_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(policy=_public_policy(row))


@policies_bp.post("/api/admin/policies/<int:policy_id>/reject")
def reject_policy(policy_id):
    admin, error = require_admin()
    if error:
        return error
    row, error = _pending_or_error(policy_id)
    if error:
        return error
    row.state = "Rejected"
    row.reviewer_id = admin.id
    row.reviewed_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(policy=_public_policy(row))
