"""Module: lc / cancelling a draft.
cancelDraft takes one draft that was never sent off the trade, with a reason. The draft is kept and
shown as it was; its bank line is free for a new draft.
Scope: SOW step 5; BRD S5-A02; defaults Q-S5-A02-1, Q-S5-A03-1
"""

from apps.core.audit import Change
from apps.core.engines.commands import refuse
from apps.core.errors import NotFound
from apps.lc.models import LCApplication
from apps.lc.packs import Status, require_state
from apps.lc.sources import live_values
from apps.trades import steps

# Longest draft id accepted, in digits.
ID_DIGITS = 12
# States a draft can be cancelled in; an approved pack is returned to draft first.
CANCELLABLE = {Status.DRAFT, Status.SUBMITTED, Status.ON_HOLD}


def cancel(app: LCApplication, reason: str) -> None:
    """Purpose:  Mark a draft cancelled, keep its values and free its bank line.
    Inputs:   app - the draft; reason - why.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the draft and the reason are kept, never deleted.
    Scope:    defaults Q-S5-A02-1, Q-S5-A03-1
    """
    # The values it was made with; a later change of a source must not change the record.
    app.values = app.values or live_values(app)
    # Cancelled, with the bank line free for a new draft.
    app.status, app.allocation, app.cancel_reason = Status.CANCELLED, None, reason[:300]
    # Save.
    app.save(update_fields=["values", "status", "allocation", "cancel_reason", "updated_at"])


def draft_named(trade, body: dict) -> LCApplication:
    """Purpose:  The LC draft a command names by its id.
    Inputs:   trade - the trade; body - the command body with "lc" (the pack's id).
    Output:   the draft.
    Errors:   NotFound when this trade has no such draft.
    Security: OWASP A01/A03 - digits only, and only drafts of this trade.
    Scope:    default Q-S5-A02-1
    """
    # The typed id.
    text = str(body.get("lc", ""))
    # Digits of a sensible length only; anything else names no draft.
    pk = int(text) if text.isdecimal() and len(text) <= ID_DIGITS else 0
    # The draft of this trade.
    app = LCApplication.objects.filter(trade=trade, pk=pk).select_related("bank", "trade").first()
    # Unknown.
    if app is None:
        # Plain message.
        raise NotFound(code="PACK_NOT_FOUND", message="This trade has no such LC draft.")
    # Found.
    return app


def cancel_draft(trade, body: dict, _user) -> Change:
    """Purpose:  Command cancelDraft: cancel one draft that is not approved or sent yet; it is kept.
    Inputs:   trade; body {"lc", "reason"}; _user - unused.
    Output:   the audit sentence.
    Errors:   ValidationFailed without a reason; NotFound; InvalidTransition (409) for other states.
    Security: OWASP A04 - the state is checked on the server; A09 - the reason is kept.
    Scope:    BRD S5-A02; default Q-S5-A02-1
    """
    # Step 5 only.
    steps.must_be_open(trade, 5)
    # The draft and the reason.
    app, reason = draft_named(trade, body), steps.reason_of(body)
    # Not approved, issued or cancelled already.
    require_state(app, CANCELLABLE, "Only a draft that is not approved or sent yet can be cancelled.")
    # A draft put on hold after it went to the bank.
    if app.sent_at:
        # Plain sentence.
        refuse("This LC was already sent to the bank, so it cannot be cancelled here.", code="PACK_STATE")
    # Cancelled.
    cancel(app, reason)
    # Audit sentence.
    return Change(f"Cancelled the LC draft for {app.bank}: {reason}", "LC draft", "Draft", "Cancelled")
