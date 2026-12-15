"""PS-12 learned transport and food weights."""

import csv
import math
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.settings import FIXED_FOOD_VALUE, FIXED_TRANSPORT_VALUE
from app.weights import (
    fit_from_pct,
    fit_weight,
    get_weights,
    monthly_petrol_average,
    refresh,
)

_PASSWORD = "secret12"
_TRAINING_CSV = (
    Path(__file__).resolve().parent.parent / "data" / "polisense_training_monthly.csv"
)


def _linear_pairs(slope, n=40, start=1.0):
    x = [float(start + i) for i in range(n)]
    y = [slope * value for value in x]
    return x, y


def test_perfect_linear_is_accepted():
    x, y = _linear_pairs(0.5, n=40)
    result = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    assert result["accepted"] is True
    assert result["n_train"] >= 24
    assert result["n_test"] == max(12, math.ceil(0.20 * 40))
    assert Decimal(result["factor"]) == Decimal("0.5000")
    assert result["holdout_mae_learned"] < result["holdout_mae_fixed"]
    assert result["confidence"] in ("strong", "weak")


def test_fewer_than_min_pairs_gives_default():
    x, y = _linear_pairs(0.5, n=30)
    result = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    assert result["n_train"] < 24
    assert result["accepted"] is False


def test_negative_slope_is_rejected():
    x, y = _linear_pairs(-0.4, n=40)
    result = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    assert result["accepted"] is False


def test_slope_above_one_is_rejected():
    x, y = _linear_pairs(1.4, n=40)
    result = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    assert result["accepted"] is False


def test_random_noise_is_rejected():
    x = [float(i) for i in range(1, 41)]
    y = [((i * 17) % 10) - 5 for i in range(1, 41)]
    result = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    assert result["accepted"] is False


def test_missing_month_is_not_bridged():
    petrol = {}
    index = {}
    # 27 consecutive months -> 26 pairs, then a one-month gap, then 3
    # months -> 2 pairs. Bridging the gap would make 29 pairs.
    for offset in range(27):
        year = 2020 + (offset // 12)
        month = (offset % 12) + 1
        key = f"{year:04d}-{month:02d}"
        petrol[key] = 100 + offset
        index[key] = 200 + offset
    for offset in range(29, 32):
        year = 2020 + (offset // 12)
        month = (offset % 12) + 1
        key = f"{year:04d}-{month:02d}"
        petrol[key] = 100 + offset
        index[key] = 200 + offset
    result = fit_weight(
        petrol, index, fixed_weight=0.30, earliest_month="2020-01", min_pairs=1
    )
    assert result["n_train"] + result["n_test"] == 28


def test_months_before_earliest_are_ignored():
    petrol = {}
    index = {}
    for year in (2018, 2019, 2020, 2021):
        for month in range(1, 13):
            key = f"{year:04d}-{month:02d}"
            petrol[key] = 100 + year + month
            index[key] = 200 + year + month
    result = fit_weight(
        petrol,
        index,
        fixed_weight=0.30,
        earliest_month="2019-07",
        min_pairs=1,
    )
    # 2019-07 through 2021-12 = 30 months -> 29 consecutive pairs.
    assert result["n_train"] + result["n_test"] == 29


def test_learned_worse_than_fixed_on_holdout_is_rejected():
    # Training follows slope 0.5; holdout follows slope 0.30 so the fixed
    # weight wins on the holdout MAE check.
    x_train = [float(i) for i in range(1, 29)]
    y_train = [0.5 * value for value in x_train]
    x_test = [float(i) for i in range(29, 41)]
    y_test = [0.30 * value for value in x_test]
    result = fit_from_pct(
        x_train + x_test, y_train + y_test, fixed_weight=0.30, min_pairs=24
    )
    assert result["accepted"] is False
    assert result["holdout_mae_learned"] >= result["holdout_mae_fixed"]


def test_same_input_gives_same_output_twice():
    x, y = _linear_pairs(0.45, n=40)
    first = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    second = fit_from_pct(x, y, fixed_weight=0.30, min_pairs=24)
    assert first == second


def test_use_learned_weights_false_returns_settings(app):
    refresh()
    with app.app_context():
        assert app.config["USE_LEARNED_WEIGHTS"] is False
        transport, food, info = get_weights()
    assert transport == Decimal(str(FIXED_TRANSPORT_VALUE))
    assert food == Decimal(str(FIXED_FOOD_VALUE))
    assert info["transport"]["source"] == "default"
    assert info["food"]["source"] == "default"


def test_monthly_petrol_average_weights_days_in_a_30_day_month():
    rows = [
        (date(2024, 4, 1), Decimal("200.00")),
        (date(2024, 4, 16), Decimal("260.00")),
    ]
    averages = monthly_petrol_average(rows)
    # April has 30 days: 15 at 200, 15 at 260, average 230.
    assert averages == {"2024-04": Decimal("230")}


def test_calculate_keeps_old_numbers_and_adds_weight_source(client):
    refresh()
    registered = client.post(
        "/api/register",
        json={"email": "weights@example.com", "password": _PASSWORD},
    )
    assert registered.status_code == 201
    saved = client.put(
        "/api/expenses",
        json={
            "salary": 80000,
            "transport_cost": 10000,
            "food_cost": 20000,
            "fuel_cost": 5000,
        },
    )
    assert saved.status_code == 200

    rise = client.post("/api/analysis/calculate", json={"change_percent": 10})
    assert rise.status_code == 200
    body = rise.get_json()
    assert body["transport_impact"] == 300
    assert body["food_impact"] == 400
    assert body["fuel_impact"] == 500
    assert body["total_impact"] == 1200
    assert body["severity"] == "Low"
    assert body["weight_source"] == {"transport": "default", "food": "default"}
    assert "weight_confidence" in body
    assert "transport_factor" in body
    assert "food_factor" in body


def test_training_csv_transport_fit_and_food_smoke():
    if not _TRAINING_CSV.is_file():
        pytest.skip("backend/data/polisense_training_monthly.csv is missing")

    rows = list(csv.DictReader(_TRAINING_CSV.open(encoding="utf-8")))
    ordered = [row for row in rows if row["split"] in ("train", "test")]
    assert ordered

    petrol = [float(row["petrol_pct_lag0"]) for row in ordered]
    transport = [float(row["target_transport_pct"]) for row in ordered]
    food = [float(row["target_food_pct"]) for row in ordered]

    transport_fit = fit_from_pct(petrol, transport, fixed_weight=0.30, min_pairs=24)
    assert transport_fit["accepted"] is True
    factor = Decimal(transport_fit["factor"])
    assert Decimal("0.40") <= factor <= Decimal("0.60")
    assert transport_fit["holdout_mae_learned"] < transport_fit["holdout_mae_fixed"]

    food_fit = fit_from_pct(petrol, food, fixed_weight=0.20, min_pairs=24)
    print("training csv food fit:", food_fit)
    assert isinstance(food_fit, dict)
    assert "accepted" in food_fit
