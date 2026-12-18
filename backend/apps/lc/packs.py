"""Module: lc / shared pack helpers.
Finds the pack a Step 5 command names, checks its state and gives its values, so every command
handler checks these things the same way.
Scope: SOW step 5; BRD S5-A07..S5-A09
"""

from apps.core.engines.commands import refuse
from apps.core.errors import NotFound, ValidationFailed
from apps.lc.models import LCApplication
from apps.lc.sources import live_values
from apps.trades import steps

# Shortcut to the states.
Status = LCApplication.Status
# States whose values are frozen at generation; the screen shows what went into the files.
FROZEN = frozenset({Status.SUBMITTED, Status.APPROVED, Status.SENT, Status.ISSUED, Status.CANCELLED})
# Stored states that are not an LC Status: each is a draft with a flag (Q13).
FLAGGED = frozenset({Status.ON_HOLD, Status.CANCELLED})


def shown_state(app: LCApplication) -> LCApplication.Status:
    """Purpose:  The LC Status of a pack: one of the five Q13 values.
    Inputs:   app - the pack.
    Output:   the status; a pack on hold or cancelled is a draft (see flags_of).
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09, S6-F15; default Q13
    """
    # On hold and cancelled are not statuses.
    return Status.DRAFT if app.status in FLAGGED else Status(app.status)


def flags_of(app: LCApplication) -> dict[str, bool]:
    """Purpose:  Whether a pack is on hold or cancelled.
    Inputs:   app - the pack.
    Output:   {"onHold", "cancelled"}.
    Errors:   none.
    Security: none.
    Scope:    default Q13
    """
    # One flag each.
    return {"onHold": app.status == Status.ON_HOLD, "cancelled": app.status == Status.CANCELLED}


def live_of(trade):
    """Purpose:  The trade's LC drafts that are not cancelled.
    Inputs:   trade - the trade.
    Output:   queryset of LC applications, oldest first.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-A02-1
    """
    # Cancelled drafts are kept but no longer count.
    return LCApplication.objects.filter(trade=trade).exclude(status=Status.CANCELLED)


def bank_id_of(body: dict) -> int:
    """Purpose:  Read the bank id a pack command names.
    Inputs:   body - the command body.
    Output:   the bank id.
    Errors:   ValidationFailed when it is not a whole number.
    Security: OWASP A03 - checked before it selects anything.
    Scope:    SOW step 5
    """
    # Digits only, as text or number.
    text = str(body.get("bank", "")).strip()
    # Refuse anything else.
    if not text.isdigit() or isinstance(body.get("bank"), bool):
        # Plain message.
        raise ValidationFailed(code="BANK_INVALID", message="Choose a bank of this trade.")
    # The id.
    return int(text)


def packs_named(trade, body: dict) -> list[LCApplication]:
    """Purpose:  The live packs of a trade a command can mean.
    Inputs:   trade - the trade; body - with "bank", and with "lc" when one pack is named.
    Output:   the bank's live packs, or only the one named.
    Errors:   ValidationFailed for a bad bank id.
    Security: OWASP A01 - only packs of this trade.
    Scope:    SOW step 5; default Q-S4-A02-1
    """
    # The bank's live packs.
    packs = live_of(trade).select_related("bank", "trade", "allocation").filter(bank_id=bank_id_of(body))
    # The id named, if any.
    named = str(body.get("lc") or "")
    # That one only, when named.
    return [app for app in packs if named in ("", str(app.pk))]


def open_pack(trade, body: dict) -> LCApplication:
    """Purpose:  The live pack a Step 5 command is about, while Step 5 is open.
    Inputs:   trade - the trade; body - the command body with "bank", and "lc" (the pack's id) when the
              bank has a pack for more than one vessel.
    Output:   the LC application.
    Errors:   InvalidTransition when Step 5 is not open, or when two packs fit and none is named;
              NotFound when the bank has no live pack.
    Security: OWASP A01 - only packs of this trade, only while the step is open; A04 - never a guess
              between two packs.
    Scope:    SOW step 5; default Q-S4-A02-1
    """
    # Step 5 must be open.
    steps.must_be_open(trade, 5)
    # Those the command can mean.
    fits = packs_named(trade, body)
    # None for this bank.
    if not fits:
        # Plain message.
        raise NotFound(code="PACK_NOT_FOUND", message="This bank has no LC draft on this trade.")
    # One for each of several vessels.
    if len(fits) > 1:
        # 409.
        refuse("This bank has an LC for more than one vessel. Choose the LC.", code="PACK_NOT_NAMED")
    # Found.
    return fits[0]


def require_state(app: LCApplication, allowed: set, message: str) -> None:
    """Purpose:  Stop a command when the pack is not in one of the allowed states.
    Inputs:   app - the pack; allowed - states; message - plain sentence for the screen.
    Output:   none.
    Errors:   InvalidTransition (409).
    Security: OWASP A04 - the state is checked on the server.
    Scope:    SOW step 5; default Q13
    """
    # Other states are refused.
    if app.status not in allowed:
        # Plain sentence.
        refuse(message, code="PACK_STATE")


def base_of(app: LCApplication) -> dict:
    """Purpose:  The source values of a pack: frozen once submitted, read live while in draft.
    Inputs:   app - the pack.
    Output:   key to value.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A07 (the approver sees what goes to the bank)
    """
    # Frozen packs show the values that went into their files.
    return app.values if app.status in FROZEN and app.values else live_values(app)


def mark_changed(app: LCApplication) -> None:
    """Purpose:  Mark the pack's documents out of date after a change to its values.
    Inputs:   app - the pack (saved by the caller).
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - a pack is never submitted with files that miss a later change.
    Scope:    BRD S5-A08 (an edit applies to every document of the draft)
    """
    # Generate again before submitting.
    app.generated_at = None
