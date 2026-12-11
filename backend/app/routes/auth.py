"""Register, log in, log out, and read the current user."""

import re

from flask import Blueprint, jsonify, request, session
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import User
from app.passwords import hash_password, password_problem, verify_password
from app.sessions import login_session, logout_session

auth_bp = Blueprint("auth", __name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_EMAIL_TAKEN = "An account with this email already exists."
_LOGIN_FAILED = "Email or password is incorrect."
_LOGIN_REQUIRED = "Login required."


def _error(message, status):
    return jsonify(error=message), status


def _public_user(user):
    return {"id": user.id, "email": user.email, "role": user.role}


def _read_json():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, _error("Request body must be JSON.", 400)
    return data, None


def _credentials(data, check_strength):
    """Read email and password. Strength is checked only when registering."""
    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not email.strip():
        return None, _error("Email is required.", 400)
    email = email.strip().lower()
    if len(email) > 255 or _EMAIL_RE.fullmatch(email) is None:
        return None, _error("Enter a valid email address.", 400)

    if not isinstance(password, str) or password == "":
        return None, _error("Password is required.", 400)
    if check_strength:
        problem = password_problem(password)
        if problem:
            return None, _error(problem, 400)
    return (email, password), None


def _current_user():
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


@auth_bp.post("/api/register")
def register():
    data, error = _read_json()
    if error:
        return error
    parsed, error = _credentials(data, check_strength=True)
    if error:
        return error
    email, password = parsed

    if User.query.filter_by(email=email).first() is not None:
        return _error(_EMAIL_TAKEN, 409)

    user = User(email=email, password_hash=hash_password(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _error(_EMAIL_TAKEN, 409)

    login_session(user.id)
    return jsonify(user=_public_user(user)), 201


@auth_bp.post("/api/login")
def login():
    data, error = _read_json()
    if error:
        return error
    parsed, error = _credentials(data, check_strength=False)
    if error:
        return error
    email, password = parsed

    user = User.query.filter_by(email=email).first()
    password_hash = user.password_hash if user is not None else None
    if not verify_password(password, password_hash):
        return _error(_LOGIN_FAILED, 401)

    login_session(user.id)
    return jsonify(user=_public_user(user))


@auth_bp.post("/api/logout")
def logout():
    logout_session()
    return jsonify(status="ok")


@auth_bp.get("/api/me")
def me():
    user = _current_user()
    if user is None:
        if session.get("user_id") is not None:
            logout_session()
        return _error(_LOGIN_REQUIRED, 401)
    return jsonify(user=_public_user(user))
