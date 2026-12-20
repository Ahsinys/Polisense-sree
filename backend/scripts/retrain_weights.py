"""Retrain the learned weights from the development database.

Run from the backend folder:

    python scripts\\retrain_weights.py

Refits transport and food from petrol_prices and cpi_data, stores one row
per target in weight_retrain_runs, and prints the scores. Refuses to run
under testing or production.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from app.retrain import run_retrain


def _fmt(value, digits=4):
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def format_table(result):
    """Return the two result rows of one run as aligned text."""
    headers = [
        "target", "accepted", "factor", "confidence", "n_train", "n_test",
        "slope", "p_value", "r_squared", "mae_learned", "mae_fixed", "status",
    ]
    lines = []
    for item in result["results"]:
        lines.append(
            [
                item["target"],
                "yes" if item["accepted"] else "no",
                _fmt(item["factor"]),
                _fmt(item["confidence"]),
                _fmt(item["n_train"]),
                _fmt(item["n_test"]),
                _fmt(item["slope"]),
                _fmt(item["p_value"]),
                _fmt(item["r_squared"]),
                _fmt(item["holdout_mae_learned"]),
                _fmt(item["holdout_mae_fixed"]),
                item["status"],
            ]
        )
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in lines))
        for i in range(len(headers))
    ]
    out = ["  ".join(headers[i].ljust(widths[i]) for i in range(len(headers)))]
    for row in lines:
        out.append("  ".join(row[i].ljust(widths[i]) for i in range(len(headers))))
    for item in result["results"]:
        if item["reason"] and item["reason"] != "accepted":
            out.append(f"{item['target']}: {item['reason']}")
        if item["note"]:
            out.append(f"{item['target']}: WARNING {item['note']}")
    return "\n".join(out)


def main():
    app = create_app("development")
    if app.config.get("TESTING"):
        print("Refusing to run: TESTING is set.")
        return 1
    with app.app_context():
        result = run_retrain(triggered_by=None)
    print("Run", result["run_id"], "at", result["created_at"])
    print(format_table(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
