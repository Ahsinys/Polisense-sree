"""PS-1 register and log in.

Covers a successful registration that starts a session, rejected
duplicates and weak passwords, and a login error that stays the same
whether or not the email is registered.
"""

import bcrypt
import pytest

from app.models import User

_VALID_PASSWORD = "secret12"
_TAKEN = "An account with this email already exists."
_WEAK = "Password must be at least 8 characters and include a letter and a number."
_LOGIN_FAILED = "Email or password is incorrect."


def _user_count(app):
    with app.app_context():
        return User.query.count()


def test_register_creates_account_and_logs_in(client, app):
    """Valid details create a user, store a bcrypt hash, and start a session."""
    response = client.post(
        "/api/register",
        json={
            "email": "Ali@Example.com",
            "password": _VALID_PASSWORD,
            "role": "admin",
        },
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["user"]["email"] == "ali@example.com"
    assert body["user"]["role"] == "user"
    raw = response.get_data(as_text=True)
    assert _VALID_PASSWORD not in raw
    assert "password_hash" not in raw

    cookie = response.headers.get("Set-Cookie", "")
    assert cookie.startswith("session=")
    assert "HttpOnly" in cookie
    assert "ali@example.com" not in cookie
    assert "user_id" not in cookie

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "ali@example.com"

    with app.app_context():
        user = User.query.one()
        assert user.role == "user"
        assert user.password_hash != _VALID_PASSWORD
        assert bcrypt.checkpw(_VALID_PASSWORD.encode(), user.password_hash.encode())


def test_duplicate_email_is_rejected(client, app):
    """An email that is already used returns a clear error and adds no row."""
    first = client.post(
        "/api/register",
        json={"email": "ali@example.com", "password": _VALID_PASSWORD},
    )
    assert first.status_code == 201

    second = app.test_client().post(
        "/api/register",
        json={"email": "ALI@example.com", "password": "another12"},
    )

    assert second.status_code == 409
    assert second.get_json()["error"] == _TAKEN
    assert _user_count(app) == 1


@pytest.mark.parametrize(
    "password",
    [
        pytest.param("secret1", id="under-8"),
        pytest.param("password", id="no-number"),
        pytest.param("12345678", id="no-letter"),
    ],
)
def test_weak_password_is_rejected(client, app, password):
    """A weak password returns a clear error and creates no account."""
    response = client.post(
        "/api/register",
        json={"email": "ali@example.com", "password": password},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == _WEAK
    assert _user_count(app) == 0


def test_wrong_password_hides_whether_email_exists(client, app):
    """A wrong password and an unknown email return the same general error."""
    created = client.post(
        "/api/register",
        json={"email": "ali@example.com", "password": _VALID_PASSWORD},
    )
    assert created.status_code == 201
    assert client.post("/api/logout").status_code == 200

    wrong = client.post(
        "/api/login",
        json={"email": "ali@example.com", "password": "wrong123"},
    )
    unknown = app.test_client().post(
        "/api/login",
        json={"email": "nobody@example.com", "password": "wrong123"},
    )

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json() == {"error": _LOGIN_FAILED}
    text = wrong.get_data(as_text=True).lower()
    for phrase in ("exist", "not found", "no account", "no user", "registered"):
        assert phrase not in text
    assert "ali@example.com" not in text
    assert "nobody@example.com" not in text
    assert client.get("/api/me").status_code == 401
    assert _user_count(app) == 1


def test_login_logout_and_me(client):
    """Login restores the session, logout ends it, and /api/me requires it."""
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me").get_json()["error"] == "Login required."

    client.post(
        "/api/register",
        json={"email": "ali@example.com", "password": _VALID_PASSWORD},
    )
    assert client.post("/api/logout").get_json() == {"status": "ok"}
    assert client.get("/api/me").status_code == 401

    logged_in = client.post(
        "/api/login",
        json={"email": "ali@example.com", "password": _VALID_PASSWORD},
    )
    assert logged_in.status_code == 200
    assert logged_in.get_json()["user"]["email"] == "ali@example.com"
    assert client.get("/api/me").status_code == 200
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401
