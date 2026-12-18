"""Module: plan / the values of an LC line that can change, by the key the screens use.
One place knows how each value is stored, shown and what its change makes out of date.
Scope: decision D32; BRD S4-A02
"""

from collections.abc import Callable
from dataclasses import dataclass

from apps.plan import setters as s
from apps.plan.cells import QTY_STEP, RATE_STEP, short
from apps.plan.hooks import Effect
from apps.plan.lines import supplier_of, vessel_of
from apps.plan.models import LCLine


def payment_text(line: LCLine) -> str:
    """Purpose:  The payment type in plain words.
    Inputs:   line - the line.
    Output:   for example "180 days from BL".
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Usance names its days.
    if line.payment_kind == LCLine.Payment.USANCE:
        # With the days.
        return f"{line.payment_days} days from BL"
    # The label of the kind, empty when unknown.
    return line.get_payment_kind_display() or ""


def vessel_name(line: LCLine) -> str:
    """Purpose:  The vessel name of a line.
    Inputs:   line - the line.
    Output:   the name of the trade's vessel, else the one in the plan.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # The trade's own vessel first.
    return getattr(vessel_of(line), "vessel_name", "") or line.vessel_text


def number_text(column: str) -> Callable[[LCLine], str]:
    """Purpose:  Make the text of a number column.
    Inputs:   column - the column.
    Output:   a function from line to text.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Empty when there is no number.
    return lambda line: short(getattr(line, column)) if getattr(line, column) else ""


@dataclass(frozen=True)
class LineField:
    """One value of a line that can change."""

    # Name on the screens and in the history.
    label: str
    # Checks and stores a value.
    store: Callable[[LCLine, object], None]
    # The stored value as text.
    show: Callable[[LCLine], str]
    # What a change makes out of date; None for nothing.
    effect: Effect | None


# Setters of the two numbers.
SET_QTY = s.number_setter("quantity_mt", QTY_STEP, "quantity")
# The price per MT.
SET_RATE = s.number_setter("rate", RATE_STEP, "rate")
# Every value, in the order changes are applied: the trade first, because the others depend on it.
FIELDS = {
    "trade": LineField("Trade", s.set_trade, lambda line: str(line.trade or ""), Effect.MOVED),
    "supplier": LineField(
        "Supplier", s.set_supplier, lambda line: str(supplier_of(line) or ""), Effect.MOVED
    ),
    "vessel": LineField("Vessel", s.set_vessel, vessel_name, Effect.VESSEL),
    "bank": LineField("LC bank", s.set_bank, lambda line: str(line.bank or ""), Effect.TERMS),
    "qty": LineField("Quantity (MT)", SET_QTY, number_text("quantity_mt"), Effect.TERMS),
    "rate": LineField("Rate per MT", SET_RATE, number_text("rate"), Effect.TERMS),
    "currency": LineField("Currency", s.set_currency, lambda line: line.currency, Effect.TERMS),
    "date": LineField("LC date", s.set_date, lambda line: str(line.lc_date or ""), Effect.DATE),
    "payment": LineField("Payment type", s.set_payment, payment_text, Effect.TERMS),
    "commodity": LineField("Commodity", s.set_commodity, lambda line: line.commodity_text, None),
}
# Values a user can change on the screens.
SCREEN_KEYS = FIELDS.keys() - {"commodity"}
# Columns that keep a name as the plan writes it.
WRITTEN = {"bank": "bank_text", "supplier": "supplier_text", "commodity": "commodity_text"}
