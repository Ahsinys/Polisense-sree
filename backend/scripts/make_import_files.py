"""Build admin-import CSVs from the final OGRA and CPI series.

Run from the backend folder:

    python scripts\\make_import_files.py

Writes backend/data/import/petrol_prices.csv and backend/data/import/cpi.csv
in the shape expected by app.imports.import_csv.
"""

from __future__ import annotations

import csv
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.imports import (  # noqa: E402
    _CPI_COLUMNS,
    _PETROL_COLUMNS,
    _fieldnames,
    _parse_date,
    _parse_month,
    _parse_positive,
)

_TWOPLACES = Decimal("0.01")
_MAX_UPLOAD_BYTES = 2 * 1024 * 1024
_CPI_EARLIEST = "2019-07"

_DATA_DIR = BACKEND_DIR / "data"
_OUT_DIR = _DATA_DIR / "import"
_OGRA_SOURCE = _DATA_DIR / "ogra_petrol_prices_final.csv"
_CPI_SOURCE = _DATA_DIR / "cpi_monthly_final.csv"
_PETROL_OUT = _OUT_DIR / "petrol_prices.csv"
_CPI_OUT = _OUT_DIR / "cpi.csv"


def _money(text):
    amount = Decimal(str(text).strip()).quantize(_TWOPLACES, rounding=ROUND_HALF_UP)
    return format(amount, "f")


def build_petrol_rows():
    rows = []
    skipped_empty = 0
    with _OGRA_SOURCE.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            price_text = (raw.get("ms_price") or "").strip()
            if price_text == "":
                skipped_empty += 1
                continue
            effective_date = (raw.get("effective_date") or "").strip()
            rows.append(
                {
                    "effective_date": effective_date,
                    "price_per_litre": _money(price_text),
                }
            )
    # One row per effective_date; later rows win if a date repeats.
    by_date = {}
    for row in rows:
        by_date[row["effective_date"]] = row
    ordered = [by_date[key] for key in sorted(by_date)]
    return ordered, skipped_empty


def build_cpi_rows():
    rows = []
    skipped_before = 0
    with _CPI_SOURCE.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            month_text = (raw.get("month") or "").strip()
            # Source stores YYYY-MM-01; the importer wants YYYY-MM.
            month_key = month_text[:7]
            if month_key < _CPI_EARLIEST:
                skipped_before += 1
                continue
            rows.append(
                {
                    "month": month_key,
                    "transport_index": _money(raw.get("cpi_transport")),
                    "food_index": _money(raw.get("cpi_food")),
                }
            )
    by_month = {}
    for row in rows:
        by_month[row["month"]] = row
    ordered = [by_month[key] for key in sorted(by_month)]
    return ordered, skipped_before


def write_csv(path, fieldnames, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def dry_run_petrol(text):
    reader = csv.DictReader(__import__("io").StringIO(text))
    fieldnames = _fieldnames(reader)
    missing = [name for name in _PETROL_COLUMNS if name not in fieldnames]
    if missing:
        return f"The CSV is missing columns: {', '.join(missing)}.", None

    saved = 0
    rejected = []
    for row_number, raw in enumerate(reader, start=2):
        row = {key.strip(): value for key, value in raw.items() if key}
        effective_date, reason = _parse_date(row.get("effective_date"))
        if reason:
            rejected.append({"row": row_number, "reason": reason})
            continue
        price, reason = _parse_positive(row.get("price_per_litre"), "price_per_litre")
        if reason:
            rejected.append({"row": row_number, "reason": reason})
            continue
        if effective_date is None or price is None:
            rejected.append({"row": row_number, "reason": "row failed validation."})
            continue
        saved += 1
    return None, {
        "saved_count": saved,
        "rejected_count": len(rejected),
        "rejected": rejected,
    }


def dry_run_cpi(text):
    reader = csv.DictReader(__import__("io").StringIO(text))
    fieldnames = _fieldnames(reader)
    missing = [name for name in _CPI_COLUMNS if name not in fieldnames]
    if missing:
        return f"The CSV is missing columns: {', '.join(missing)}.", None

    saved = 0
    rejected = []
    for row_number, raw in enumerate(reader, start=2):
        row = {key.strip(): value for key, value in raw.items() if key}
        month, reason = _parse_month(row.get("month"))
        if reason:
            rejected.append({"row": row_number, "reason": reason})
            continue
        transport, reason = _parse_positive(
            row.get("transport_index"), "transport_index"
        )
        if reason:
            rejected.append({"row": row_number, "reason": reason})
            continue
        food, reason = _parse_positive(row.get("food_index"), "food_index")
        if reason:
            rejected.append({"row": row_number, "reason": reason})
            continue
        if month is None or transport is None or food is None:
            rejected.append({"row": row_number, "reason": "row failed validation."})
            continue
        saved += 1
    return None, {
        "saved_count": saved,
        "rejected_count": len(rejected),
        "rejected": rejected,
    }


def main():
    petrol_rows, skipped_empty = build_petrol_rows()
    cpi_rows, skipped_before = build_cpi_rows()

    write_csv(_PETROL_OUT, list(_PETROL_COLUMNS), petrol_rows)
    write_csv(_CPI_OUT, list(_CPI_COLUMNS), cpi_rows)

    petrol_bytes = _PETROL_OUT.stat().st_size
    cpi_bytes = _CPI_OUT.stat().st_size

    print("Wrote", _PETROL_OUT)
    print("  data rows:", len(petrol_rows), "(skipped empty ms_price:", skipped_empty, ")")
    print("  size bytes:", petrol_bytes)
    print("Wrote", _CPI_OUT)
    print(
        "  data rows:",
        len(cpi_rows),
        "(skipped months before",
        _CPI_EARLIEST + ":",
        skipped_before,
        ")",
    )
    print("  size bytes:", cpi_bytes)

    if petrol_bytes > _MAX_UPLOAD_BYTES or cpi_bytes > _MAX_UPLOAD_BYTES:
        print("ERROR: a file is over the 2 MB upload limit.")
        return 1

    petrol_text = _PETROL_OUT.read_text(encoding="utf-8")
    cpi_text = _CPI_OUT.read_text(encoding="utf-8")

    print("Dry run (importer parsers only, no database writes)")
    error, petrol_result = dry_run_petrol(petrol_text)
    if error:
        print("  petrol file error:", error)
        return 1
    print(
        "  petrol would save:",
        petrol_result["saved_count"],
        "reject:",
        petrol_result["rejected_count"],
    )
    for item in petrol_result["rejected"][:20]:
        print("   ", item)

    error, cpi_result = dry_run_cpi(cpi_text)
    if error:
        print("  cpi file error:", error)
        return 1
    print(
        "  cpi would save:",
        cpi_result["saved_count"],
        "reject:",
        cpi_result["rejected_count"],
    )
    for item in cpi_result["rejected"][:20]:
        print("   ", item)

    if petrol_result["rejected_count"] or cpi_result["rejected_count"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
