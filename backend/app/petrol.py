"""Convert a manual petrol price change into a percent.

This module is pure: it does not read the database or the request.
"""

from decimal import Decimal


def rupees_to_change_percent(value, price_per_litre):
    """Convert a rupee-per-litre change into a percent of the current price.

    change_percent = value / price_per_litre * 100

    A result of 10 means a 10% rise. A result of -10 means a 10% fall.
    price_per_litre must be positive.
    """
    change = Decimal(value)
    price = Decimal(price_per_litre)
    if price <= 0:
        raise ValueError("price_per_litre must be a positive number")
    return change / price * Decimal(100)
