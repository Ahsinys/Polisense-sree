"""Rupee impact of a petrol price change.

The function is pure: it does not read the database or the request.
Transport and food weights come from app.settings, not from literals here.
"""

from decimal import Decimal, ROUND_HALF_UP

from app.settings import FIXED_FOOD_VALUE, FIXED_TRANSPORT_VALUE


def _whole_rupees(amount):
    """Round half up to a whole rupee. 1.5 becomes 2, and -1.5 becomes -2."""
    rounded = Decimal(amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(rounded)


def calculate_rupee_impact(transport_cost, food_cost, fuel_cost, change_percent):
    """Return the monthly rupee impact of a percent change in the petrol price.

    change_percent is in percentage points: 10 means a 10% rise, -10 a 10% fall.

    transport_impact = transport_cost x (change_percent/100 x fixed transport value)
    food_impact = food_cost x (change_percent/100 x fixed food value)
    fuel_impact = fuel_cost x (change_percent/100)

    Each impact is rounded to a whole rupee. The total is the sum of those three.
    """
    share = Decimal(change_percent) / Decimal(100)
    transport_weight = Decimal(str(FIXED_TRANSPORT_VALUE))
    food_weight = Decimal(str(FIXED_FOOD_VALUE))

    transport_impact = _whole_rupees(
        Decimal(transport_cost) * (share * transport_weight)
    )
    food_impact = _whole_rupees(Decimal(food_cost) * (share * food_weight))
    fuel_impact = _whole_rupees(Decimal(fuel_cost) * share)
    return {
        "transport_impact": transport_impact,
        "food_impact": food_impact,
        "fuel_impact": fuel_impact,
        "total_impact": transport_impact + food_impact + fuel_impact,
    }
