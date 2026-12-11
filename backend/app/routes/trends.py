"""Historical petrol prices and CPI, for a logged-in user."""

from flask import Blueprint, jsonify, request, session

from app import db
from app.models import User
from app.trends import cpi_rows, parse_bounds, petrol_rows

trends_bp = Blueprint("trends", __name__)

_LOGIN_REQUIRED = "Login required."


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def _range():
    parsed, message = parse_bounds(request.args.get("from"), request.args.get("to"))
    if message:
        return None, _error(message, 400)
    return parsed, None


@trends_bp.get("/api/trends/petrol")
def petrol_trend():
    if _current_user() is None:
        return _error(_LOGIN_REQUIRED, 401)
    bounds, error = _range()
    if error:
        return error
    start, end = bounds
    return jsonify(prices=petrol_rows(start, end))


@trends_bp.get("/api/trends/cpi")
def cpi_trend():
    if _current_user() is None:
        return _error(_LOGIN_REQUIRED, 401)
    bounds, error = _range()
    if error:
        return error
    start, end = bounds
    return jsonify(cpi=cpi_rows(start, end))
