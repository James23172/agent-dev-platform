"""Shopping total exercise. Money is represented in integer cents."""


def calculate_total(unit_price_cents, quantity, discount_percent=0):
    """Return the final amount in cents. This starter contains bugs."""
    subtotal = unit_price_cents * quantity
    return subtotal - discount_percent
