"""Module: plan / the rate and the value of an LC line.
Bank limits are not kept in this system (D40).
Scope: decisions D31, D40
"""

from decimal import Decimal

from apps.plan.models import LCLine

# Smallest part of an amount.
CENT = Decimal("0.01")


def rate_of(line: LCLine) -> Decimal | None:
    """Purpose:  The price per MT an LC line is worked out with.
    Inputs:   line.
    Output:   its own rate, else the contract price, else None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Own rate first.
    return line.rate if line.rate is not None else getattr(line.trade, "price_per_mt", None)


def value_of(line: LCLine) -> Decimal | None:
    """Purpose:  The value of the planned LC.
    Inputs:   line.
    Output:   quantity x rate in the currency of the line, or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The rate.
    rate = rate_of(line)
    # Both known.
    return (line.quantity_mt * rate).quantize(CENT) if line.quantity_mt and rate else None
