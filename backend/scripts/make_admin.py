"""Promote an existing account to admin.

Run this from the backend folder:

    python scripts\\make_admin.py email@example.com

The change is written to the development database. Register the account
first. The email is matched in lower case, the same way registration stores it.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import User


def promote_to_admin(email):
    """Set role to admin. Returns (ok, message)."""
    normalized = email.strip().lower()
    if normalized == "":
        return False, "An email address is required."
    user = User.query.filter_by(email=normalized).first()
    if user is None:
        return False, f"No account found for {normalized}."
    user.role = "admin"
    db.session.commit()
    return True, f"{normalized} is now an admin."


def main(argv):
    if len(argv) != 2:
        print("Usage: python scripts\\make_admin.py email")
        return 1
    app = create_app("development")
    with app.app_context():
        ok, message = promote_to_admin(argv[1])
    print(message)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
