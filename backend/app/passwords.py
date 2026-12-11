"""Password rules and bcrypt hashing for registration and login."""

import bcrypt

# Checked when the real account is missing so login timing stays similar.
_DUMMY_PASSWORD_HASH = bcrypt.hashpw(b"polisense-dummy-password", bcrypt.gensalt())

_PASSWORD_RULE = (
    "Password must be at least 8 characters and include a letter and a number."
)


def password_problem(password):
    """Return a clear error for a weak password, or None when it is allowed.

    A password is weak when it is under 8 characters, has no letter, or has
    no number. bcrypt also only uses the first 72 bytes, so longer values
    are rejected rather than stored in truncated form.
    """
    if len(password.encode("utf-8")) > 72:
        return "Password must be at most 72 bytes."
    if (
        len(password) < 8
        or not any(character.isalpha() for character in password)
        or not any(character.isdigit() for character in password)
    ):
        return _PASSWORD_RULE
    return None


def hash_password(password):
    """Return a bcrypt hash string for a password that already passed the rules."""
    digest = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return digest.decode("utf-8")


def verify_password(password, password_hash):
    """Return True when the password matches the stored bcrypt hash.

    A missing hash still runs a bcrypt comparison against a dummy hash and
    then returns False. Callers can use one error for unknown emails and
    wrong passwords.
    """
    encoded = password.encode("utf-8")
    try:
        if not password_hash:
            bcrypt.checkpw(encoded, _DUMMY_PASSWORD_HASH)
            return False
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except ValueError:
        return False
