"""Fixed inputs for the petrol-price impact calculation.

FIXED_TRANSPORT_VALUE and FIXED_FOOD_VALUE are read by the rupee-impact
calculator. The severity limits are read by app/severity.py. All of
these numbers are placeholders and are to be tuned.
"""

# Weight applied to the transport part of a petrol price change.
# Placeholder — to be tuned.
FIXED_TRANSPORT_VALUE = 0.30

# Weight applied to the food part of a petrol price change.
# Placeholder — to be tuned.
FIXED_FOOD_VALUE = 0.20

# Severity limits as a share of monthly salary: abs(total impact) / salary.
# Placeholder values — to be tuned.
# A share exactly on a limit gets the higher label.
#   below SEVERITY_LOW_LIMIT                         -> Low
#   from SEVERITY_LOW_LIMIT up to the medium limit   -> Medium
#   from SEVERITY_MEDIUM_LIMIT upward                -> High
# SEVERITY_HIGH_LIMIT is inside High. A share exactly on it is High,
# because High is the top label and there is nothing higher.
SEVERITY_LOW_LIMIT = 0.02
SEVERITY_MEDIUM_LIMIT = 0.05
SEVERITY_HIGH_LIMIT = 0.10

# Labels for those bands. The text is part of the API.
SEVERITY_LABEL_LOW = "Low"
SEVERITY_LABEL_MEDIUM = "Medium"
SEVERITY_LABEL_HIGH = "High"
