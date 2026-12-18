"""Module: lc / cancelling a draft.
Scope: decision D32; BRD S5-A02
"""

from apps.lc.models import LCApplication
from apps.lc.packs import Status
from apps.lc.sources import live_values


def cancel(app: LCApplication, reason: str) -> None:
    """Purpose:  Mark a draft cancelled, keep its values and free its line.
    Inputs:   app - the draft; reason - why.
    Output:   none.
    Errors:   none.
    Security: never called for an application that the bank has.
    Scope:    BRD S5-A02; default Q-S5-A03-1
    """
    # Values at the time, for the history.
    app.values = app.values or live_values(app)
    # Cancelled, without a line.
    app.status, app.line, app.cancel_reason = Status.CANCELLED, None, reason[:300]
    # Saved.
    app.save(update_fields=["values", "status", "line", "cancel_reason", "updated_at"])
