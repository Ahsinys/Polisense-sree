"""Admin routes to retrain the learned weights and read the run history."""

from flask import Blueprint, jsonify, request

from app.retrain import list_runs, run_retrain
from app.routes.admin import require_admin

retrain_bp = Blueprint("retrain", __name__)


@retrain_bp.post("/api/admin/weights/retrain")
def retrain_weights():
    user, error = require_admin()
    if error:
        return error
    try:
        result = run_retrain(triggered_by=user.id)
    except Exception:  # noqa: BLE001 - report a clean error, not a traceback
        return jsonify(error="Retraining could not be saved."), 500
    return jsonify(result), 201


@retrain_bp.get("/api/admin/weights/retrain")
def retrain_history():
    _user, error = require_admin()
    if error:
        return error
    limit = request.args.get("limit", default=20, type=int)
    return jsonify(runs=list_runs(limit))
