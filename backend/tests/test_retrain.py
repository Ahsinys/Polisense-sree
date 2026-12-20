"""PS-17 retrain and retest the learned weights.

A run refits transport and food from the current tables, stores one row per
target, clears the weight cache, and flags an accepted fit that is clearly
worse than the previous accepted one. Only an admin may call the routes.
"""

import io
from datetime import date
from decimal import Decimal

import pytest

from app import db, weights
from app.models import CpiData, PetrolPrice, WeightRetrainRun
from app.retrain import list_runs, run_retrain
from app.settings import FIXED_FOOD_VALUE, FIXED_TRANSPORT_VALUE
from scripts.make_admin import promote_to_admin
from scripts.retrain_weights import format_table

_PASSWORD = "secret12"

# Monthly petrol rises and falls, in percent. The pattern repeats.
_PETROL_STEPS = [5.0, -3.0, 8.0, -6.0, 2.0, 7.0, -4.0, 3.0, -5.0, 6.0]


@pytest.fixture(autouse=True)
def _clean_cache():
    weights.refresh()
    yield
    weights.refresh()


def _register(client, email):
    response = client.post(
        "/api/register", json={"email": email, "password": _PASSWORD}
    )
    assert response.status_code == 201


def _admin(client, email="admin@example.com"):
    _register(client, email)
    ok, message = promote_to_admin(email)
    assert ok, message


def _month(index):
    """Month number 0 is 2020-01."""
    return date(2020 + index // 12, index % 12 + 1, 1)


def _seed(months=40, transport_slope=0.5):
    """Petrol and CPI rows where transport follows petrol and food does not.

    Each petrol price takes effect on the first day of its month, so the
    monthly average equals that price. Transport moves by transport_slope of
    the petrol change. Food moves on a pattern unrelated to petrol.
    """
    petrol = 200.0
    transport = 150.0
    for i in range(months):
        step = _PETROL_STEPS[i % len(_PETROL_STEPS)]
        if i > 0:
            petrol *= 1 + step / 100
            transport *= 1 + transport_slope * step / 100
        food = 100.0 + ((i * 7) % 5) * 2
        db.session.add(
            PetrolPrice(effective_date=_month(i), price_per_litre=round(petrol, 2))
        )
        db.session.add(
            CpiData(
                month=_month(i),
                transport_index=round(transport, 2),
                food_index=round(food, 2),
            )
        )
    db.session.commit()


def _post(client):
    return client.post("/api/admin/weights/retrain")


def test_retrain_requires_login(client):
    assert _post(client).status_code == 401
    assert client.get("/api/admin/weights/retrain").status_code == 401


def test_retrain_is_forbidden_for_a_normal_user(client):
    _register(client, "user@example.com")
    assert _post(client).status_code == 403
    assert client.get("/api/admin/weights/retrain").status_code == 403


def test_admin_retrain_returns_two_results_and_stores_rows(client, app):
    _admin(client)
    _seed()
    response = _post(client)
    assert response.status_code == 201
    body = response.get_json()
    assert [item["target"] for item in body["results"]] == ["transport", "food"]
    transport, food = body["results"]
    assert transport["accepted"] is True
    assert Decimal("0.40") <= Decimal(transport["factor"]) <= Decimal("0.60")
    assert transport["holdout_mae_learned"] < transport["holdout_mae_fixed"]
    assert transport["status"] == "ok"
    assert food["accepted"] is False
    assert food["factor"] is None

    rows = WeightRetrainRun.query.order_by(WeightRetrainRun.id).all()
    assert len(rows) == 2
    assert {row.run_id for row in rows} == {body["run_id"]}
    assert rows[0].triggered_by == rows[1].triggered_by is not None


def test_rejected_fit_is_stored_with_its_reason(client):
    _admin(client)
    _seed()
    body = _post(client).get_json()
    food = body["results"][1]
    assert food["accepted"] is False
    assert food["reason"]
    stored = WeightRetrainRun.query.filter_by(target="food").one()
    assert stored.accepted is False
    assert stored.reason == food["reason"]
    assert stored.confidence is None


def test_too_little_data_stores_two_rejected_rows_and_does_not_raise(client):
    _admin(client)
    response = _post(client)
    assert response.status_code == 201
    results = response.get_json()["results"]
    assert len(results) == 2
    assert all(item["accepted"] is False for item in results)
    assert all(item["reason"] for item in results)
    assert WeightRetrainRun.query.count() == 2


def test_history_lists_newest_first_with_both_targets(client):
    _admin(client)
    _seed()
    first = _post(client).get_json()["run_id"]
    second = _post(client).get_json()["run_id"]
    assert first != second

    history = client.get("/api/admin/weights/retrain").get_json()["runs"]
    assert [run["run_id"] for run in history] == [second, first]
    for run in history:
        assert [item["target"] for item in run["results"]] == ["transport", "food"]

    limited = client.get("/api/admin/weights/retrain?limit=1").get_json()["runs"]
    assert [run["run_id"] for run in limited] == [second]


def test_history_is_empty_before_any_run(client):
    _admin(client)
    assert client.get("/api/admin/weights/retrain").get_json() == {"runs": []}


def test_cache_is_cleared_after_a_retrain(client, app):
    app.config["USE_LEARNED_WEIGHTS"] = True
    _admin(client)

    transport, food, info = weights.get_weights()
    assert info["transport"]["source"] == "default"
    assert transport == Decimal(str(FIXED_TRANSPORT_VALUE))

    _seed()
    # The cache is stale: it still holds the defaults from the empty tables.
    _, _, stale = weights.get_weights()
    assert stale["transport"]["source"] == "default"

    assert _post(client).status_code == 201
    transport, food, info = weights.get_weights()
    assert info["transport"]["source"] == "learned"
    assert Decimal("0.40") <= transport <= Decimal("0.60")
    assert info["food"]["source"] == "default"
    assert food == Decimal(str(FIXED_FOOD_VALUE))


def test_fit_current_does_not_touch_the_cache(app):
    app.config["USE_LEARNED_WEIGHTS"] = True
    _seed()
    weights.get_weights()
    cached = weights._CACHE
    assert cached is not None
    fits = weights.fit_current()
    assert set(fits) == {"transport", "food"}
    assert weights._CACHE is cached


def test_worse_new_fit_is_marked_as_a_warning(client, app):
    _admin(client)
    _seed()
    # A previous accepted transport run with a much smaller holdout error.
    db.session.add(
        WeightRetrainRun(
            run_id="a" * 32,
            target="transport",
            accepted=True,
            factor="0.5000",
            holdout_mae_learned=0.0001,
            holdout_mae_fixed=2.0,
            reason="accepted",
            status="ok",
        )
    )
    db.session.commit()

    body = _post(client).get_json()
    transport = body["results"][0]
    assert transport["accepted"] is True
    assert transport["status"] == "warning"
    assert "10 percent" in transport["note"]
    # The warning never blocks the fit.
    assert transport["factor"] is not None


def test_new_fit_is_ok_when_the_previous_error_was_larger(client):
    _admin(client)
    _seed()
    db.session.add(
        WeightRetrainRun(
            run_id="b" * 32,
            target="transport",
            accepted=True,
            factor="0.4000",
            holdout_mae_learned=5.0,
            holdout_mae_fixed=6.0,
            reason="accepted",
            status="ok",
        )
    )
    db.session.commit()
    transport = _post(client).get_json()["results"][0]
    assert transport["status"] == "ok"
    assert transport["note"] is None


def test_a_fit_error_is_stored_as_failed_and_does_not_raise(app, monkeypatch):
    def boom(session=None):
        raise RuntimeError("database offline")

    monkeypatch.setattr(weights, "fit_current", boom)
    result = run_retrain(triggered_by=None)
    assert [item["status"] for item in result["results"]] == ["failed", "failed"]
    assert all(item["accepted"] is False for item in result["results"])
    assert "database offline" in result["results"][0]["reason"]
    assert WeightRetrainRun.query.count() == 2


def test_result_says_whether_live_weights_are_enabled(client, app):
    _admin(client)
    assert _post(client).get_json()["live_weights_enabled"] is False
    app.config["USE_LEARNED_WEIGHTS"] = True
    assert _post(client).get_json()["live_weights_enabled"] is True


def test_import_clears_the_cache_only_when_rows_were_saved(client, app):
    app.config["USE_LEARNED_WEIGHTS"] = True
    _admin(client)
    weights.get_weights()
    assert weights._CACHE is not None

    bad = client.post(
        "/api/admin/import",
        data={
            "type": "petrol",
            "file": (io.BytesIO(b"effective_date,price_per_litre\nbad,abc\n"), "p.csv"),
        },
    )
    assert bad.status_code == 200
    assert bad.get_json()["saved_count"] == 0
    assert weights._CACHE is not None

    good = client.post(
        "/api/admin/import",
        data={
            "type": "petrol",
            "file": (
                io.BytesIO(b"effective_date,price_per_litre\n2025-01-01,250.00\n"),
                "p.csv",
            ),
        },
    )
    assert good.status_code == 200
    assert good.get_json()["saved_count"] == 1
    assert weights._CACHE is None


def test_list_runs_caps_the_limit(app):
    for _ in range(3):
        run_retrain(triggered_by=None)
    assert len(list_runs(limit=2)) == 2
    assert len(list_runs(limit=0)) == 1
    assert len(list_runs(limit=1000)) == 3


def test_script_table_shows_both_targets_and_the_reason(app):
    _seed()
    result = run_retrain(triggered_by=None)
    text = format_table(result)
    assert "transport" in text and "food" in text
    assert "accepted" in text.splitlines()[0]
    assert "food:" in text  # the rejection reason is printed
