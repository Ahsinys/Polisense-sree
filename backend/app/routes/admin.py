"""Admin CSV import for petrol prices and CPI indexes."""

from flask import Blueprint, jsonify, request, session

from app import db, weights
from app.imports import import_csv
from app.models import User

admin_bp = Blueprint("admin", __name__)

_MAX_BYTES = 2 * 1024 * 1024
_LOGIN_REQUIRED = "Login required."
_ADMIN_REQUIRED = "Admin access is required."


def _error(message, status):
    return jsonify(error=message), status


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def require_admin():
    """Return (user, None) for an admin, or (None, response) otherwise.

    A signed-out caller gets 401. A signed-in user who is not an admin gets 403.
    """
    user = _current_user()
    if user is None:
        return None, _error(_LOGIN_REQUIRED, 401)
    if user.role != "admin":
        return None, _error(_ADMIN_REQUIRED, 403)
    return user, None


@admin_bp.post("/api/admin/import")
def import_file():
    _user, error = require_admin()
    if error:
        return error

    kind = request.form.get("type")
    if kind is None or kind.strip() == "":
        return _error("type is required.", 400)
    kind = kind.strip().lower()
    if kind not in ("petrol", "cpi"):
        return _error("type must be petrol or cpi.", 400)

    uploaded = request.files.get("file")
    if uploaded is None or not (uploaded.filename or "").strip():
        return _error("A CSV file is required.", 400)
    if not uploaded.filename.lower().endswith(".csv"):
        return _error("The file must be a .csv file.", 400)

    raw = uploaded.read()
    if len(raw) > _MAX_BYTES:
        return _error("The file must be 2 MB or smaller.", 400)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return _error("The file must be UTF-8 text.", 400)

    message, result = import_csv(kind, text)
    if message:
        return _error(message, 400)
    if result["saved_count"] > 0:
        # New petrol or CPI rows change the fit, so the next Calculate must
        # refit instead of using the cached weights.
        weights.refresh()
    return jsonify(result)
