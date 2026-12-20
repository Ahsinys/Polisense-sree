"""Retrain and retest the learned transport and food weights (PS-17).

One run refits both weights from the petrol_prices and cpi_data tables as
they are now, stores the scores of each fit, and clears the in-memory cache
in app.weights so the next Calculate uses the new numbers. The acceptance
rules stay in app.weights. This module only runs them, records the result,
and compares it with the previous accepted run.

The live weights are never pinned. They are always refit from the current
data, so there is nothing to roll back. The history is a record of what each
fit looked like at the time.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import current_app, has_app_context
from sqlalchemy import func

from app import db, weights
from app.models import WeightRetrainRun

TARGETS = ("transport", "food")

# A new accepted fit gets a warning when its holdout error is more than this
# share above the previous accepted run for the same target.
WARNING_RATIO = 1.10

_SCORE_FIELDS = (
    "n_train",
    "n_test",
    "slope",
    "p_value",
    "r_squared",
    "holdout_mae_learned",
    "holdout_mae_fixed",
)


def run_retrain(triggered_by=None):
    """Refit both weights, store one row per target, and clear the cache.

    Returns {"run_id", "created_at", "triggered_by", "live_weights_enabled",
    "results"}. A fit that cannot run is stored as a rejected, failed row.
    A database error is rolled back and raised to the caller.
    """
    run_id = uuid.uuid4().hex
    created_at = datetime.now(timezone.utc)

    fits = None
    failure = None
    try:
        fits = weights.fit_current()
    except Exception as error:  # noqa: BLE001 - a failed fit must not crash
        failure = f"retrain failed: {error}"

    rows = []
    for target in TARGETS:
        if fits is None:
            row = _failed_row(run_id, created_at, triggered_by, target, failure)
        else:
            row = _row_from_fit(run_id, created_at, triggered_by, target, fits[target])
            _apply_warning(row)
        rows.append(row)

    try:
        db.session.add_all(rows)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    weights.refresh()
    return {
        "run_id": run_id,
        "created_at": created_at.isoformat(),
        "triggered_by": triggered_by,
        "live_weights_enabled": _live_weights_enabled(),
        "results": [row_to_dict(row) for row in rows],
    }


def list_runs(limit=20):
    """Return the newest runs first, each with its transport and food rows."""
    limit = max(1, min(int(limit), 100))
    newest = (
        db.session.query(
            WeightRetrainRun.run_id,
            func.max(WeightRetrainRun.id).label("last_id"),
        )
        .group_by(WeightRetrainRun.run_id)
        .order_by(func.max(WeightRetrainRun.id).desc())
        .limit(limit)
        .all()
    )
    run_ids = [item[0] for item in newest]
    if not run_ids:
        return []

    rows = (
        WeightRetrainRun.query.filter(WeightRetrainRun.run_id.in_(run_ids))
        .order_by(WeightRetrainRun.id.asc())
        .all()
    )
    grouped = {run_id: [] for run_id in run_ids}
    for row in rows:
        grouped[row.run_id].append(row)

    runs = []
    for run_id in run_ids:
        group = sorted(grouped[run_id], key=lambda item: TARGETS.index(item.target))
        first = group[0]
        runs.append(
            {
                "run_id": run_id,
                "created_at": _iso(first.created_at),
                "triggered_by": first.triggered_by,
                "results": [row_to_dict(item) for item in group],
            }
        )
    return runs


def row_to_dict(row):
    return {
        "target": row.target,
        "accepted": bool(row.accepted),
        "factor": row.factor,
        "confidence": row.confidence,
        "n_train": row.n_train,
        "n_test": row.n_test,
        "slope": row.slope,
        "p_value": row.p_value,
        "r_squared": row.r_squared,
        "holdout_mae_learned": row.holdout_mae_learned,
        "holdout_mae_fixed": row.holdout_mae_fixed,
        "reason": row.reason,
        "status": row.status,
        "note": row.note,
    }


def _row_from_fit(run_id, created_at, triggered_by, target, fit):
    row = WeightRetrainRun(
        run_id=run_id,
        created_at=created_at,
        triggered_by=triggered_by,
        target=target,
        accepted=bool(fit.get("accepted")),
        factor=fit.get("factor"),
        confidence=fit.get("confidence"),
        reason=str(fit.get("reason") or "")[:255],
        status="ok",
    )
    for field in _SCORE_FIELDS:
        setattr(row, field, fit.get(field))
    return row


def _failed_row(run_id, created_at, triggered_by, target, message):
    return WeightRetrainRun(
        run_id=run_id,
        created_at=created_at,
        triggered_by=triggered_by,
        target=target,
        accepted=False,
        reason=str(message)[:255],
        status="failed",
    )


def _apply_warning(row):
    """Flag an accepted fit that is clearly worse than the last accepted one.

    The holdout window moves as new months arrive, so the two errors are not
    measured on identical months. The warning is advice for the admin. It
    never blocks the fit, which already beat the fixed weight on its own
    holdout.
    """
    if not row.accepted or row.holdout_mae_learned is None:
        return
    previous = (
        WeightRetrainRun.query.filter_by(target=row.target, accepted=True)
        .order_by(WeightRetrainRun.id.desc())
        .first()
    )
    if previous is None or previous.holdout_mae_learned is None:
        return
    limit = previous.holdout_mae_learned * WARNING_RATIO
    if row.holdout_mae_learned > limit:
        row.status = "warning"
        row.note = (
            f"Holdout error {row.holdout_mae_learned:.3f} is more than 10 percent "
            f"above the previous accepted run ({previous.holdout_mae_learned:.3f})."
        )


def _live_weights_enabled():
    if has_app_context():
        return bool(current_app.config.get("USE_LEARNED_WEIGHTS", True))
    return True


def _iso(value):
    return value.isoformat() if value is not None else None
