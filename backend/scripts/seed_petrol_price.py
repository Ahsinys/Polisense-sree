"""Insert one sample petrol price for trying POST /api/petrol-change by hand.

Run this from the backend folder until the CSV import exists:

    python scripts\\seed_petrol_price.py

The row is written to the development SQLite database. Running the script
again does not insert a second copy of the same date.
"""

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import PetrolPrice

SAMPLE_DATE = date(2026, 1, 1)
SAMPLE_PRICE = Decimal("250.00")


def main():
    app = create_app("development")
    with app.app_context():
        existing = (
            PetrolPrice.query.filter_by(effective_date=SAMPLE_DATE)
            .order_by(PetrolPrice.id.desc())
            .first()
        )
        if existing is None:
            db.session.add(
                PetrolPrice(
                    effective_date=SAMPLE_DATE,
                    price_per_litre=SAMPLE_PRICE,
                )
            )
            db.session.commit()
            print("Stored petrol price 250.00 Rs/litre effective 2026-01-01.")
        else:
            print(
                "Petrol price "
                f"{existing.price_per_litre} Rs/litre effective 2026-01-01 "
                "is already stored."
            )
    print(
        'Log in, then POST /api/petrol-change with {"mode": "rupees", "value": 25}. '
        "That is a change of 10 percent when the stored price is 250.00."
    )


if __name__ == "__main__":
    main()
