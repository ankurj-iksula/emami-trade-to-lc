"""Module: plan / what is known about an LC line and what it waits for.
Scope: decisions D31, D33, D34, D36; BRD S4-F01, S4-F02
"""

from enum import StrEnum

from django.db.models import QuerySet

from apps.core.engines.commands import refuse
from apps.core.errors import NotFound
from apps.core.values import record_id
from apps.plan.models import LCLine
from apps.plan.money import rate_of
from apps.trades.models import Trade
from apps.vessels.models import VesselNomination
from apps.vessels.records import in_play, plain_name


class State(StrEnum):
    """Where a line stands, in the order it normally moves."""

    # Not linked to a trade.
    FREE = "free"
    # Trade, vessel, quantity, bank or payment is not known.
    MISSING = "missing"
    # Waits for the funding quote.
    QUOTE = "quote"
    # Has its quote and waits for finance.
    GO_AHEAD = "goAhead"
    # The LC application can go to the bank.
    READY = "ready"
    # The signed LC application was given to the bank.
    GIVEN = "given"
    # The bank opened the LC.
    ISSUED = "issued"
    # Cash against documents: no LC.
    CAD = "cad"


def live_lines() -> QuerySet:
    """Purpose:  Every line that is not removed, with the records a screen needs.
    Inputs:   none.
    Output:   the query.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # One query for the records, one for the vessels of the trades.
    return (
        LCLine.objects.filter(removed=False)
        .select_related("trade__supplier", "bank", "supplier", "commodity", "nomination", "version")
        .select_related("quote__go_ahead_by", "quote__entered_by", "lc_application")
        .prefetch_related("trade__nominations")
    )


def lines_of(trade: Trade) -> list[LCLine]:
    """Purpose:  The LC lines of a trade.
    Inputs:   trade - the trade.
    Output:   the lines in plan order.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # In plan order.
    return list(live_lines().filter(trade=trade))


def line_named(value, trade: Trade | None = None) -> LCLine:
    """Purpose:  The line a request names.
    Inputs:   value - the id as sent; trade - the trade it must belong to, if any.
    Output:   the line.
    Errors:   NotFound.
    Security: OWASP A01 - a trade command cannot reach a line of another trade.
    Scope:    decision D31
    """
    # By id.
    found = live_lines().filter(pk=record_id(value))
    # Within the trade, when one is given.
    line = (found.filter(trade=trade) if trade else found).first()
    # Not there.
    if line is None:
        # The same answer for a line of another trade.
        raise NotFound(code="LINE_NOT_FOUND", message="This LC line was not found.")
    # The line.
    return line


def is_issued(line: LCLine) -> bool:
    """Purpose:  Say whether the bank opened the LC of a line.
    Inputs:   line - the line.
    Output:   True when its LC application has an LC number.
    Errors:   none.
    Security: none.
    Scope:    decision D36
    """
    # The reverse link is empty for a line without an application.
    return bool(getattr(getattr(line, "lc_application", None), "lc_number", ""))


def is_locked(line: LCLine) -> bool:
    """Purpose:  Say whether a line can no longer change.
    Inputs:   line - the line.
    Output:   True once its LC application was given to the bank.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # An LC number also means that the bank has it.
    return line.given_on is not None or is_issued(line)


def must_be_unlocked(line: LCLine) -> None:
    """Purpose:  Stop a change of a line that the bank already has.
    Inputs:   line - the line.
    Output:   none.
    Errors:   InvalidTransition (LINE_LOCKED).
    Security: the lock holds on the server, not only on the screen.
    Scope:    decision D32
    """
    # Given or issued.
    if is_locked(line):
        # Say why.
        refuse(
            f"The LC application of {line} was given to the bank. It cannot change now.", code="LINE_LOCKED"
        )


def by_name(vessels: list[VesselNomination], written: str) -> VesselNomination | None:
    """Purpose:  Find the vessel that the plan names.
    Inputs:   vessels - the vessels of the trade; written - the name in the plan.
    Output:   the nomination, or None.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # In the compared form, without MT or MV.
    wanted = plain_name(written)
    # The newest with this name.
    return next((vessel for vessel in vessels if wanted and plain_name(vessel.vessel_name) == wanted), None)


def vessel_of(line: LCLine) -> VesselNomination | None:
    """Purpose:  The vessel of a line.
    Inputs:   line - the line.
    Output:   the vessel a user chose; else the one the plan names; else the only vessel of the trade.
    Errors:   none.
    Security: none.
    Scope:    decision D31 (one contract can ship on several vessels)
    """
    # Vessels of the trade that are pending or approved.
    vessels = in_play(line.trade)
    # Chosen and still in play.
    if line.nomination in vessels:
        # The choice.
        return line.nomination
    # By name, or the only one.
    return by_name(vessels, line.vessel_text) or (vessels[0] if len(vessels) == 1 else None)


def supplier_of(line: LCLine):
    """Purpose:  The supplier of a line.
    Inputs:   line - the line.
    Output:   the supplier of its trade, else that of the line.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # The trade decides once it knows its supplier.
    return getattr(line.trade, "supplier", None) or line.supplier


def is_cad(line: LCLine) -> bool:
    """Purpose:  Say whether a line is cash against documents.
    Inputs:   line - the line.
    Output:   True when no LC is opened for it.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Its payment type.
    return line.payment_kind == LCLine.Payment.CAD


def missing_of(line: LCLine) -> list[str]:
    """Purpose:  The values a line still needs before finance can be asked for the quote.
    Inputs:   line - the line.
    Output:   their names in plain words.
    Errors:   none.
    Security: none.
    Scope:    decision D34 (trade, vessel, LC bank and quantity)
    """
    # Each value with its name.
    needed = {
        "trade": line.trade_id,
        "vessel": vessel_of(line),
        "quantity": line.quantity_mt,
        "rate": rate_of(line),
        "LC bank": line.bank_id,
        "payment type": line.payment_kind,
    }
    # Those that are empty.
    return [name for name, value in needed.items() if not value]


def open_state(line: LCLine) -> State:
    """Purpose:  Where a line stands before its LC application goes to the bank.
    Inputs:   line - a linked line that needs an LC.
    Output:   the state.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # A value is missing.
    if missing_of(line):
        # Nothing to ask for yet.
        return State.MISSING
    # The funding quote, with at least one part.
    quote = getattr(line, "quote", None)
    # None yet.
    if quote is None or not quote.parts:
        # Finance must send it.
        return State.QUOTE
    # With or without the go-ahead of finance.
    return State.READY if quote.go_ahead_at else State.GO_AHEAD


def state_of(line: LCLine) -> State:
    """Purpose:  Where a line stands.
    Inputs:   line - the line.
    Output:   the state.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D34, D36
    """
    # The first rule that fits, strongest first.
    rules = (
        (is_issued(line), State.ISSUED),
        (line.given_on is not None, State.GIVEN),
        (line.trade_id is None, State.FREE),
        (is_cad(line), State.CAD),
    )
    # Else it depends on its values and its quote.
    return next((state for fits, state in rules if fits), None) or open_state(line)
