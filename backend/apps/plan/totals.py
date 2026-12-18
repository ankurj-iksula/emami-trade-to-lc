"""Module: plan / the LC lines of a trade against its contract quantity.
Scope: BRD S4-A02, S4-F02; decision D31
"""

from decimal import Decimal

from apps.plan.lines import live_lines
from apps.plan.models import LCLine
from apps.trades.models import Trade
from apps.trades.values import first_number

# Shown while the contract quantity is not known.
NO_QUANTITY = "The contract quantity is not known yet."


def mt(quantity) -> str:
    """Purpose:  Write a quantity for a message.
    Inputs:   quantity - metric tonnes.
    Output:   for example "6,000" or "6,000.5".
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A02
    """
    # Thousands separators, no trailing zeros.
    return f"{Decimal(quantity):,.3f}".rstrip("0").rstrip(".")


def band(trade: Trade) -> tuple[Decimal, Decimal] | None:
    """Purpose:  The total quantity the lines of a trade may have.
    Inputs:   trade - the trade.
    Output:   (lowest, highest): contract quantity plus or minus its tolerance, or None when not known.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A02
    """
    # No contract quantity yet.
    if trade.quantity_mt is None:
        # Nothing to compare with.
        return None
    # Tolerance in tonnes.
    part = trade.quantity_mt * (first_number(trade.tolerance) or 0) / 100
    # Both limits.
    return trade.quantity_mt - part, trade.quantity_mt + part


def total_of(lines: list[LCLine]) -> Decimal:
    """Purpose:  Add up the quantities of lines.
    Inputs:   lines - the lines.
    Output:   the total in metric tonnes.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A02
    """
    # Unknown quantities count as nothing.
    return sum((line.quantity_mt or Decimal(0) for line in lines), Decimal(0))


def total_reason(trade: Trade, lines: list[LCLine]) -> str:
    """Purpose:  Say why the lines of a trade do not fit its contract.
    Inputs:   trade - the trade; lines - its LC lines.
    Output:   a sentence, or an empty text when they fit.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A02
    """
    # Allowed total and total now.
    limits, total = band(trade), total_of(lines)
    # Not known.
    if limits is None:
        # Plain message.
        return NO_QUANTITY
    # Within the tolerance.
    if limits[0] <= total <= limits[1]:
        # Fits.
        return ""
    # Say both numbers.
    return f"The LC lines total {mt(total)} MT. They must total {mt(limits[0])} to {mt(limits[1])} MT."


def totals_view(trade: Trade, lines: list[LCLine]) -> dict:
    """Purpose:  The total of the lines for the trade screen.
    Inputs:   trade - the trade; lines - its LC lines.
    Output:   lineTotals of the contract.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A02
    """
    # Limits, if known.
    limits, reason = band(trade) or (None, None), total_reason(trade, lines)
    # Plain numbers.
    low, high = (None if limit is None else float(limit) for limit in limits)
    # Shape.
    return {
        "total": float(total_of(lines)),
        "low": low,
        "high": high,
        "ok": not reason,
        "text": reason or None,
    }


def suggested(trade: Trade) -> list[LCLine]:
    """Purpose:  Free lines that may belong to a trade.
    Inputs:   trade - the trade.
    Output:   lines without a trade, of the same supplier and, where both are known, the same commodity.
    Errors:   none.
    Security: none.
    Scope:    decision D31 (a user links them)
    """
    # Nothing to compare with.
    if trade.supplier_id is None:
        # No suggestion.
        return []
    # Same supplier.
    free = live_lines().filter(trade__isnull=True, supplier_id=trade.supplier_id)
    # Commodities that fit.
    fits = {None, trade.commodity_master_id}
    # Every commodity fits while the trade's own is not known.
    return [line for line in free if trade.commodity_master_id is None or line.commodity_id in fits]
