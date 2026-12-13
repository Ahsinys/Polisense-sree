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

# quantize exponent for rounding to one whole rupee.
WHOLE_RUPEE = Decimal("1")

TRANSPORT_IMPACT_KEY = "transport_impact"
FOOD_IMPACT_KEY = "food_impact"
FUEL_IMPACT_KEY = "fuel_impact"
TOTAL_IMPACT_KEY = "total_impact"


def _whole_rupees(amount):
    """Round half up to a whole rupee. 1.5 becomes 2, and -1.5 becomes -2."""
    rounded = Decimal(amount).quantize(WHOLE_RUPEE, rounding=ROUND_HALF_UP)
    return int(rounded)


def _unrounded_impact(cost, change_percent, factor):
    """Unrounded impact: cost x (change_percent/100 x factor)."""
    share = Decimal(change_percent) / PERCENT_DIVISOR
    weight = Decimal(str(factor))
    return Decimal(cost) * (share * weight)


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

    Each impact is rounded to a whole rupee. The total is the sum of those
    three rounded amounts, not a rounding of the unrounded sum.
    """
    transport_impact = _whole_rupees(
        _unrounded_impact(transport_cost, change_percent, transport_factor)
    )
    food_impact = _whole_rupees(
        _unrounded_impact(food_cost, change_percent, food_factor)
    )
    fuel_impact = _whole_rupees(
        _unrounded_impact(fuel_cost, change_percent, FUEL_WEIGHT)
    )
    return {
        TRANSPORT_IMPACT_KEY: transport_impact,
        FOOD_IMPACT_KEY: food_impact,
        FUEL_IMPACT_KEY: fuel_impact,
        TOTAL_IMPACT_KEY: transport_impact + food_impact + fuel_impact,
    }
