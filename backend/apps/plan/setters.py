"""Module: plan / checking and storing the values of an LC line.
Scope: decision D32; BRD S4-A02
"""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

from apps.core.api import get_or_404
from apps.core.errors import ValidationFailed
from apps.core.values import record_id
from apps.masters.models import Bank, Supplier
from apps.plan.cells import decimal_in
from apps.plan.models import LCLine
from apps.trades.currency import CODES
from apps.trades.models import Trade
from apps.vessels.records import in_play

# Longest usance, and longest record id.
DAYS_MAX = 3650


def bad(message: str) -> ValidationFailed:
    """Purpose:  The error for a value that cannot be used.
    Inputs:   message - a plain sentence.
    Output:   the error to raise.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # One code for every value.
    return ValidationFailed(code="LINE_VALUE_INVALID", message=message)


def set_date(line: LCLine, value) -> None:
    """Purpose:  Set the LC date.
    Inputs:   line - the line; value - an ISO day.
    Output:   none.
    Errors:   ValidationFailed.
    Security: only finance reaches this (edit.check_keys).
    Scope:    decision D32
    """
    try:
        # Day only.
        line.lc_date = date.fromisoformat(str(value)[:10])
    except ValueError:  # failure path
        # Plain message.
        raise bad("Enter the LC date as a date.") from None


def set_bank(line: LCLine, value) -> None:
    """Purpose:  Set the bank that opens the LC.
    Inputs:   line - the line; value - the bank's id.
    Output:   none.
    Errors:   NotFound.
    Security: only a bank of the Bank Master.
    Scope:    decision D32
    """
    # A bank in use.
    line.bank = get_or_404(Bank.objects.filter(is_active=True), record_id(value))


def set_supplier(line: LCLine, value) -> None:
    """Purpose:  Set the supplier; a line of another supplier leaves its trade.
    Inputs:   line - the line; value - the supplier's id.
    Output:   none.
    Errors:   NotFound.
    Security: only a supplier of the Supplier Master.
    Scope:    decision D32
    """
    # The record.
    line.supplier = get_or_404(Supplier.objects.all(), record_id(value))
    # The trade belongs to its own supplier.
    if line.trade and line.trade.supplier_id not in (None, line.supplier_id):
        # Free again.
        line.trade = line.nomination = None


def chosen_vessel(vessels: list, value):
    """Purpose:  The vessel a user chose.
    Inputs:   vessels - the vessels of the trade; value - the id from the screen.
    Output:   the vessel.
    Errors:   ValidationFailed for any other id.
    Security: OWASP A01 - a vessel of this trade only.
    Scope:    decision D32
    """
    # Same id.
    found = next((item for item in vessels if str(item.pk) == str(value)), None)
    # Not one of them.
    if found is None:
        # Plain message.
        raise bad("Choose one of the vessels of this trade.")
    # The vessel.
    return found


def set_vessel(line: LCLine, value) -> None:
    """Purpose:  Set the vessel: one of the trade's vessels, or a name while the line has none to choose.
    Inputs:   line - the line; value - the id of a nomination, or a name.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A01 - only a vessel of the same trade.
    Scope:    decision D31
    """
    # Vessels of the trade.
    vessels = in_play(line.trade)
    # The line must name one of them.
    if vessels:
        # As chosen.
        line.nomination = chosen_vessel(vessels, value)
        # Its name.
        line.vessel_text = line.nomination.vessel_name
        # Done.
        return
    # A name only, while there is no vessel to choose.
    line.nomination, line.vessel_text = None, str(value or "").strip()[:120]


def number_setter(column: str, step: Decimal, name: str) -> Callable:
    """Purpose:  Make the setter of a number.
    Inputs:   column - the column; step - smallest stored part; name - its name in messages.
    Output:   the setter.
    Errors:   none here.
    Security: OWASP A04 - numbers are capped.
    Scope:    decision D32
    """

    def set_number(line: LCLine, value) -> None:
        """Purpose:  Store one number above zero.
        Inputs:   line - the line; value - the number as sent.
        Output:   none.
        Errors:   ValidationFailed.
        Security: see number_setter.
        Scope:    decision D32
        """
        # Read like a cell of the plan; a minus sign is not a number above zero.
        number = None if "-" in str(value) else decimal_in(str(value), step)
        # Not above zero.
        if number is None:
            # Plain message.
            raise bad(f"Enter the {name} as a number above zero.")
        # Stored.
        setattr(line, column, number)

    # The setter.
    return set_number


def set_payment(line: LCLine, value) -> None:
    """Purpose:  Set the payment type.
    Inputs:   line - the line; value - {"kind", "days"}.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 - only known kinds and whole days.
    Scope:    decisions D31, D32
    """
    # Both parts.
    sent = value if isinstance(value, dict) else {}
    # Unknown kind.
    if sent.get("kind") not in LCLine.Payment.values:
        # Plain message.
        raise bad("Choose the payment type.")
    # Stored.
    line.payment_kind, line.payment_days = sent["kind"], None
    # Usance needs its days.
    if sent["kind"] == LCLine.Payment.USANCE:
        # Checked.
        line.payment_days = days_of(sent.get("days"))


def days_of(value) -> int:
    """Purpose:  Read the usance days.
    Inputs:   value - the days as sent.
    Output:   the whole number of days.
    Errors:   ValidationFailed.
    Security: OWASP A04 - capped.
    Scope:    decision D31
    """
    # A whole number in range.
    if type(value) is not int or not 0 < value <= DAYS_MAX:
        # Plain message.
        raise bad("Enter the days from the bill of lading.")
    # Checked.
    return value


def set_trade(line: LCLine, value) -> None:
    """Purpose:  Link a line to a trade, or take it off.
    Inputs:   line - the line; value - the trade's id, or None.
    Output:   none.
    Errors:   NotFound.
    Security: none beyond the plan right.
    Scope:    decisions D31, D32
    """
    # With the supplier that the line takes over.
    trades = Trade.objects.select_related("supplier")
    # None takes the line off its trade.
    line.trade = None if value is None else get_or_404(trades, record_id(value))
    # A vessel chosen on another trade does not fit.
    line.nomination = None


def set_commodity(line: LCLine, value) -> None:
    """Purpose:  Keep the commodity the plan names.
    Inputs:   line - the line; value - a Commodity Master id or None.
    Output:   none.
    Errors:   none.
    Security: not open to the screens.
    Scope:    decision D31
    """
    # Already looked up by the reader.
    line.commodity_id = value and int(value)


def set_currency(line: LCLine, value) -> None:
    """Purpose:  Set the currency.
    Inputs:   line; value - three letters.
    Output:   none.
    Errors:   ValidationFailed for an unknown code.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Capitals.
    code = str(value or "").strip().upper()
    # Not a currency.
    if code not in CODES:
        # Plain message.
        raise bad("Enter the currency as its three letters, for example USD.")
    # Stored.
    line.currency = code
