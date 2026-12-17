"""Clear petrol_prices and cpi_data in the development database only.

Copies the SQLite file to a .backup beside it first, then deletes every
row in petrol_prices and cpi_data. Users, expenses, analyses and policy
records are left alone.

Run from the backend folder:

    python scripts\\reset_dev_sample_data.py

Refuses to run under testing or production.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import CpiData, PetrolPrice


def main():
    # Always load the development config by name. Refuse anything else.
    config_name = "development"
    if config_name in ("testing", "production"):
        print("Refusing to run: config must be development.")
        return 1

    app = create_app(config_name)
    if app.config.get("TESTING"):
        print("Refusing to run: TESTING is set.")
        return 1

    uri = app.config.get("SQLALCHEMY_DATABASE_URI") or ""
    if not uri.startswith("sqlite:///"):
        print("Refusing to run: development database is not a SQLite file.")
        print("URI:", uri)
        return 1

    db_path = Path(uri.replace("sqlite:///", "", 1))
    if db_path.name != "polisense_dev.db":
        print("Refusing to run: expected polisense_dev.db, got", db_path.name)
        return 1
    if not db_path.is_file():
        print("No development database file at", db_path)
        return 1

    backup_path = db_path.with_suffix(db_path.suffix + ".backup")
    shutil.copy2(db_path, backup_path)
    print("Backup written to", backup_path)

    with app.app_context():
        before_petrol = PetrolPrice.query.count()
        before_cpi = CpiData.query.count()
        print("Before: petrol_prices=", before_petrol, "cpi_data=", before_cpi)

        PetrolPrice.query.delete()
        CpiData.query.delete()
        db.session.commit()

        after_petrol = PetrolPrice.query.count()
        after_cpi = CpiData.query.count()
        print("After:  petrol_prices=", after_petrol, "cpi_data=", after_cpi)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
