"""Rupee impact of a petrol price change.

The function is pure: it does not read the database or the request.
Transport and food weights are parameters. When a caller omits them, the
defaults are the placeholders in app.settings.
"""

from decimal import Decimal, ROUND_HALF_UP

from app.settings import FIXED_FOOD_VALUE, FIXED_TRANSPORT_VALUE

# Percentage points per whole unit: 10 (%) / 100 = a share of 0.10.
PERCENT_DIVISOR = Decimal(100)

# Fuel is passed through in full. Transport and food use the settings weights.
FUEL_WEIGHT = Decimal(1)


def _whole_rupees(amount):
    """Round half up to a whole rupee. 1.5 becomes 2, and -1.5 becomes -2."""
    rounded = Decimal(amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(rounded)


def calculate_rupee_impact(
    transport_cost,
    food_cost,
    fuel_cost,
    change_percent,
    transport_factor=FIXED_TRANSPORT_VALUE,
    food_factor=FIXED_FOOD_VALUE,
):
    """Return the monthly rupee impact of a percent change in the petrol price.

    change_percent is in percentage points: 10 means a 10% rise, -10 a 10% fall.

    transport_factor and food_factor default to the placeholders in
    app.settings (0.30 and 0.20). The function body uses the arguments
    it was given.

    transport_impact = transport_cost x (change_percent/100 x transport_factor)
    food_impact = food_cost x (change_percent/100 x food_factor)
    fuel_impact = fuel_cost x (change_percent/100 x fuel weight)

    The fuel weight is 1, so fuel stays a full pass-through of the percent.

    Each impact is rounded to a whole rupee. The total is the sum of those three.
    """
    share = Decimal(change_percent) / PERCENT_DIVISOR
    transport_weight = Decimal(str(transport_factor))
    food_weight = Decimal(str(food_factor))
    fuel_weight = FUEL_WEIGHT

    transport_impact = _whole_rupees(
        Decimal(transport_cost) * (share * transport_weight)
    )
    food_impact = _whole_rupees(Decimal(food_cost) * (share * food_weight))
    fuel_impact = _whole_rupees(Decimal(fuel_cost) * (share * fuel_weight))
    return {
        "transport_impact": transport_impact,
        "food_impact": food_impact,
        "fuel_impact": fuel_impact,
        "total_impact": transport_impact + food_impact + fuel_impact,
    }
