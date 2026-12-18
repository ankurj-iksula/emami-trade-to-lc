"""Module: plan / what other modules do when an LC line changes.
The funding quote and the LC application belong to later modules, so they register here and this module
never imports them.
Scope: ADR-001; decisions D32, D34, D36
"""

from collections.abc import Callable
from enum import StrEnum

# Error code while an approved quote does not fit and a person has not confirmed it.
DIFFERS = "QUOTE_DIFFERS"


class Effect(StrEnum):
    """What a change of a line means for its quote and its LC application."""

    # Another trade or supplier: the LC draft no longer belongs to the line; the quote goes along (D42).
    MOVED = "moved"
    # Bank, quantity, rate, currency or payment: the go-ahead and the documents are out of date.
    TERMS = "terms"
    # LC date: the go-ahead stays while the quote is valid on the new date.
    DATE = "date"
    # Vessel: only the documents are out of date.
    VESSEL = "vessel"
    # The funding quote moved to or from the line.
    QUOTE = "quote"


# Called as hook(line, effects, user) when a line changed; each gives sentences about what it removed.
RESETS: list[Callable] = []
# Called as hook(line, effects, confirmed, user) before a change is saved; it can refuse until confirmed.
CONFIRMS: list[Callable] = []
# Called as hook(trade, user) when lines of a trade, or the trade itself, changed.
TRADES: list[Callable] = []
# Called as hook(line, user) once the changes are saved.
SETTLED: list[Callable] = []
# Called as hook(line, page) with shapes.Page; each gives more keys of the line for the screens.
PARTS: list[Callable] = []
# Called as hook(user) at the end of an action or of a read document, when every line is saved.
FINISHED: list[Callable] = []


def run_resets(line, effects: set[Effect], user) -> list[str]:
    """Purpose:  Let the later modules remove what a change made out of date.
    Inputs:   line - the changed line; effects - what changed; user - who, or None for the plan.
    Output:   sentences for the history and the change list.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Every module's sentences, when something changed.
    return [sentence for hook in RESETS if effects for sentence in hook(line, effects, user)]


def settle(line, user) -> None:
    """Purpose:  Let the later modules act on a saved line, for example make its LC draft.
    Inputs:   line; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Each module.
    for hook in SETTLED:
        # Its work.
        hook(line, user)


def run_trades(trade, user) -> None:
    """Purpose:  Let the later modules check a trade after its lines changed.
    Inputs:   trade - or None; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Each module; a free line has no trade.
    for hook in TRADES if trade else ():
        # Its work.
        hook(trade, user)


def run_settled(line, user, left=None) -> None:
    """Purpose:  Bring a saved line and its trades up to date.
    Inputs:   line; user - who acts, or None; left - the trade the line was on before, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The line.
    settle(line, user)
    # Its trade, and the one it left.
    for trade in {line.trade, left}:
        # Each once.
        run_trades(trade, user)


def run_confirms(line, effects: set[Effect], confirmed: bool, user) -> None:
    """Purpose:  Let the later modules ask before a change is saved.
    Inputs:   line - with its new values, not saved yet; effects - of the change; confirmed - the user saw
              the question; user.
    Output:   none.
    Errors:   InvalidTransition with the code QUOTE_DIFFERS when a person must confirm.
    Security: none.
    Scope:    decision D42
    """
    # Each module.
    for hook in CONFIRMS:
        # Its question.
        hook(line, effects, confirmed, user)


def run_finished(user) -> None:
    """Purpose:  Let the later modules act once at the end, for example ask finance for quotes.
    Inputs:   user - who, or None for a document.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D34 (one request for all lines, not one for each)
    """
    # In the order of the modules.
    for hook in FINISHED:
        # One module's work.
        hook(user)
