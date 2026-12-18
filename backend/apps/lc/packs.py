"""Module: lc / shared pack helpers.
Finds the pack a Step 5 command names, checks its state and gives its values, so every command
handler checks these things the same way.
Scope: SOW step 5; decisions D33, D36; BRD S5-A07 to S5-A09
"""

from apps.core.engines.commands import refuse
from apps.core.errors import NotFound
from apps.lc.models import LCApplication
from apps.lc.sources import live_values
from apps.masters.models import setting
from apps.plan.lines import line_named

# Shortcut to the states.
Status = LCApplication.Status
# States whose values are frozen; the screen shows what went into the files.
FROZEN = frozenset({Status.SUBMITTED, Status.APPROVED, Status.GIVEN, Status.ISSUED, Status.CANCELLED})
# Setting: a second person approves the pack in the system ("no" switches it off).
CHECK_SETTING = "lc_pack_check"


def needs_check() -> bool:
    """Purpose:  Say whether a second person must approve a pack in the system.
    Inputs:   none.
    Output:   True unless an administrator switched it off.
    Errors:   none.
    Security: on by default.
    Scope:    decision D36; default Q10
    """
    # Anything but "no" keeps it on.
    return setting(CHECK_SETTING) != "no"


def shown_state(app: LCApplication) -> LCApplication.Status:
    """Purpose:  The LC Status of a pack: one of the five Q13 values.
    Inputs:   app - the pack.
    Output:   the status; a cancelled pack is a draft (see is_cancelled).
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09, S6-F15; default Q13
    """
    # Cancelled is not one of the five.
    return Status.DRAFT if is_cancelled(app) else Status(app.status)


def pack_state(app: LCApplication) -> str:
    """Purpose:  The state of a pack for the Step 5 screen.
    Inputs:   app - the pack.
    Output:   the status, with "documents" for a draft whose documents are made.
    Errors:   none.
    Security: none.
    Scope:    decision D36
    """
    # Documents made, not submitted.
    has_documents = app.status == Status.DRAFT and app.generated_at is not None
    # Its own word on the screen.
    return "documents" if has_documents else shown_state(app).value


def is_cancelled(app: LCApplication) -> bool:
    """Purpose:  Say whether a pack was cancelled.
    Inputs:   app - the pack.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    default Q13
    """
    # Stored state.
    return app.status == Status.CANCELLED


def open_pack(trade, body: dict) -> LCApplication:
    """Purpose:  The pack a Step 5 command is about.
    Inputs:   trade - the trade; body - line (id).
    Output:   the pack with its line.
    Errors:   NotFound when the trade has no such line, or the line has no LC draft.
    Security: OWASP A01 - only a line of this trade.
    Scope:    decision D33 (Step 5 is open from the start)
    """
    # The line.
    line = line_named(body["line"], trade)
    # Its draft.
    app = getattr(line, "lc_application", None)
    # CAD, or no bank yet.
    if app is None:
        # Plain message.
        raise NotFound(code="PACK_NOT_FOUND", message=f"{line} has no LC draft. Choose its bank first.")
    # Both sides share the same records.
    app.line, app.trade = line, trade
    # Found.
    return app


def require_state(app: LCApplication, allowed: set, message: str) -> None:
    """Purpose:  Stop a command when the pack is not in one of the allowed states.
    Inputs:   app - the pack; allowed - states; message - why not.
    Output:   none.
    Errors:   InvalidTransition with the message.
    Security: checked on the server.
    Scope:    BRD S5-A09
    """
    # Another state.
    if app.status not in allowed:
        # Plain message.
        refuse(message, code="PACK_STATE")


def base_of(app: LCApplication) -> dict:
    """Purpose:  The source values of a pack: frozen once submitted, read live while in draft.
    Inputs:   app - the pack.
    Output:   value key to text.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A07
    """
    # Frozen values, or the sources now.
    return app.values if app.status in FROZEN and app.values else live_values(app)


def mark_changed(app: LCApplication) -> None:
    """Purpose:  Mark the pack's documents out of date after a change to its values.
    Inputs:   app - the pack.
    Output:   none; the caller saves.
    Errors:   none.
    Security: old files can never go to the bank.
    Scope:    BRD S5-A08
    """
    # Must be generated again.
    app.generated_at = None
