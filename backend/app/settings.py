"""Fixed inputs for a later petrol-price impact calculation.

Nothing in this skeleton reads these values yet. They are placeholders
and are to be tuned before the analysis feature uses them.
"""

# Weight applied to the transport part of a petrol price change.
# Placeholder — to be tuned.
FIXED_TRANSPORT_VALUE = 0.30

# Weight applied to the food part of a petrol price change.
# Placeholder — to be tuned.
FIXED_FOOD_VALUE = 0.20

# Severity limits as a share of monthly salary (total impact / salary).
# Placeholder values — to be tuned.
#   Low    when the share is at most SEVERITY_LOW_LIMIT    (2% of salary)
#   Medium when the share is at most SEVERITY_MEDIUM_LIMIT (5% of salary)
#   High   when the share is above the medium limit
# SEVERITY_HIGH_LIMIT is the reference share for a strong High result (10%).
SEVERITY_LOW_LIMIT = 0.02
SEVERITY_MEDIUM_LIMIT = 0.05
SEVERITY_HIGH_LIMIT = 0.10
