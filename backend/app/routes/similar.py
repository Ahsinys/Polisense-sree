"""Look up a past petrol change similar to the one being calculated."""

from flask import Blueprint, jsonify, request

from app.routes.analysis import _current_user, _error, _parse_change_percent
from app.similar import get_similar

similar_bp = Blueprint("similar", __name__)

_LOGIN_REQUIRED = "Login required."


@similar_bp.post("/api/analysis/similar")
def similar_change():
    user = _current_user()
    if user is None:
        return _error(_LOGIN_REQUIRED, 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Request body must be JSON.", 400)

    change_percent, message = _parse_change_percent(data)
    if message:
        return _error(message, 400)

    return jsonify(get_similar(change_percent))
