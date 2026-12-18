"""Module: lc / the LC draft of each line.
A draft exists as soon as a line has a trade and a bank. It follows its line until the application is given to
the bank.
Scope: decisions D32, D33; BRD S5-A02, S5-A03, S5-A04, S5-M06
"""

from apps.core.audit import record_action
from apps.financing.parts import percent_of
from apps.lc.cancel import cancel
from apps.lc.models import LCApplication
from apps.lc.packs import Status, mark_changed
from apps.lc.sources import CONTRACT_KEYS, contract_values, last_shipment_day, live_values
from apps.plan.hooks import Effect
from apps.plan.lines import is_cad, is_locked, lines_of, vessel_of
from apps.plan.models import LCLine
from apps.plan.money import value_of
from apps.trades import steps

# Values in the documents that come from the trade, the line or its quote.
WATCHED = (
    *CONTRACT_KEYS, "amount", "tenor", "latestShipment", "goods", "quantity", "price", "currency",
    "fundingCode", "confirmationCost", "vesselName", "imoNumber",
)  # fmt: skip
# Tenor of an LC at sight.
SIGHT_DAYS = 0
# Number of the LC application step.
LC_STEP = 5


def tenor_of(line: LCLine) -> int | None:
    """Purpose:  The tenor of a line in days.
    Inputs:   line - the line.
    Output:   usance days, 0 at sight, None when not known.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F08; decision D31
    """
    # At sight has no days.
    return SIGHT_DAYS if line.payment_kind == LCLine.Payment.SIGHT else line.payment_days


def quote_values(line: LCLine) -> dict:
    """Purpose:  Funding code and confirmation cost of a quote that finance released.
    Inputs:   line - the line.
    Output:   the two values; empty before the go-ahead.
    Errors:   none.
    Security: none.
    Scope:    decision D34; BRD S5-F06
    """
    # Only with the go-ahead.
    quote = getattr(line, "quote", None)
    # Not released.
    if quote is None or quote.go_ahead_at is None:
        # Empty values.
        return {"funding_code": "", "confirmation_pct": None}
    # Rate of the confirmation part.
    rate = quote.parts.get("conf", {}).get("rate", "")
    # As numbers for the MIS.
    return {"funding_code": quote.funding_code, "confirmation_pct": percent_of(rate)}


def line_values(line: LCLine) -> dict:
    """Purpose:  The values a draft takes from its line.
    Inputs:   line - a line with a trade and a bank.
    Output:   column values of the application.
    Errors:   none.
    Security: users cannot type these on the draft.
    Scope:    BRD S5-A02, S5-A04, S5-F02, S5-F06 to S5-F11
    """
    # Vessel of the line, if known.
    vessel = vessel_of(line)
    # All values.
    return {
        "trade": line.trade,
        "bank": line.bank,
        "quantity_mt": line.quantity_mt,
        "amount": value_of(line),
        "currency": line.currency,
        "vessel_name": getattr(vessel, "vessel_name", ""),
        "vessel_imo": getattr(vessel, "imo_number", ""),
        "latest_shipment_date": last_shipment_day(contract_values(line.trade)),
        "tenor_days": tenor_of(line),
        **quote_values(line),
    }


def draft_of(line: LCLine) -> LCApplication | None:
    """Purpose:  The LC application of a line.
    Inputs:   line - the line.
    Output:   the application, or None.
    Errors:   none.
    Security: none.
    Scope:    decision D33
    """
    # The reverse link is missing for a line without one.
    return getattr(line, "lc_application", None)


def drop_draft(line: LCLine, reason: str) -> bool:
    """Purpose:  Cancel the draft of a line; it stays in the history.
    Inputs:   line - the line; reason - why.
    Output:   True when there was a draft.
    Errors:   none.
    Security: never called for a locked line.
    Scope:    decision D32
    """
    # The draft.
    app = draft_of(line)
    # Nothing to cancel.
    if app is None:
        # No draft.
        return False
    # Kept without its line.
    cancel(app, reason)
    # Forget it on this object too.
    line._state.fields_cache.pop("lc_application", None)
    # Cancelled.
    return True


def is_stale(app: LCApplication) -> bool:
    """Purpose:  Say whether the documents of a pack no longer fit the trade or the line.
    Inputs:   app - the pack.
    Output:   True when a value in them changed since.
    Errors:   none.
    Security: a person must look at the pack again.
    Scope:    BRD S5-M06
    """
    # No documents yet.
    if app.generated_at is None:
        # Nothing can be old.
        return False
    # Values as they are now.
    now = live_values(app)
    # Any difference in a watched value.
    return any(app.values.get(key, "") != now[key] for key in WATCHED)


def back_to_draft(app: LCApplication, reason: str) -> None:
    """Purpose:  Take a pack back to draft without documents.
    Inputs:   app - the pack; reason - shown to the user.
    Output:   none.
    Errors:   none.
    Security: an approval never covers values that changed later.
    Scope:    BRD S5-M06; decision D32
    """
    # Only when there was something to take back.
    if app.status != Status.DRAFT or app.generated_at is not None:
        # History of the trade.
        record_action(
            None, "LC_PACK_OUT_OF_DATE", app.trade, f"LC documents of {app.name} are out of date: {reason}"
        )
    # Why, for the screen.
    app.return_reason = reason if app.status != Status.DRAFT else app.return_reason
    # Draft again.
    app.status = Status.DRAFT
    # No documents.
    mark_changed(app)


def needs_draft(line: LCLine) -> bool:
    """Purpose:  Say whether a line gets an LC draft.
    Inputs:   line - the line.
    Output:   True when it has a trade and a bank and is not CAD.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Trade and bank.
    known = bool(line.trade_id and line.bank_id)
    # CAD needs no LC.
    return known and not is_cad(line)


def copy_values(app: LCApplication, line: LCLine) -> None:
    """Purpose:  Copy the values of a line and its quote into its LC.
    Inputs:   app - the LC; line - its line.
    Output:   none; the caller saves.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Value by value, so that linked records are set as records.
    for key, value in line_values(line).items():
        # Copied.
        setattr(app, key, value)


def refresh(line: LCLine, _user) -> None:
    """Purpose:  Hook: make or update the LC draft of a saved line.
    Inputs:   line - the line; _user - unused.
    Output:   none.
    Errors:   none.
    Security: a line that the bank has is never touched.
    Scope:    decisions D32, D33; BRD S5-A02
    """
    # The bank has it.
    if is_locked(line):
        # Nothing changes.
        return
    # No LC, or not enough known yet.
    if not needs_draft(line):
        # An earlier draft goes.
        drop_draft(line, "The line needs no LC draft now.")
        # Done.
        return
    # Draft of the line, or a new one.
    app = draft_of(line) or LCApplication(line=line)
    # Values of the line and its quote.
    copy_values(app, line)
    # Made from other values.
    if is_stale(app):
        # The documents must be made again.
        back_to_draft(app, "A value from the trade, the LC line or the quote changed.")
    # Saved.
    app.save()


def clear_typed(app: LCApplication) -> None:
    """Purpose:  Remove what a user typed for an LC with other terms.
    Inputs:   app.
    Output:   none; the expiry date stays.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Texts in LC fields.
    app.overrides = {}
    # Declarations.
    app.fema_confirmed, app.fema_values, app.ogl_status = False, {}, ""
    # Insurance.
    app.insurance_value, app.policy_ref = None, ""


def has_work(app: LCApplication) -> bool:
    """Purpose:  Say whether a user worked on an LC draft.
    Inputs:   app.
    Output:   True with documents, typed texts or declarations.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D36
    """
    # Documents or a later state.
    made = app.generated_at is not None or app.status != Status.DRAFT
    # Typed values.
    typed = (app.overrides, app.fema_confirmed, app.fema_values, app.ogl_status, app.insurance_value)
    # Any of them.
    return made or any(typed) or bool(app.policy_ref)


def clear(app: LCApplication, effects: set) -> list[str]:
    """Purpose:  Remove the documents of a draft, and after other terms the typed values too.
    Inputs:   app; effects - of the change.
    Output:   sentences about what was removed.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D36
    """
    # Before the change.
    had_work = has_work(app)
    # Other terms.
    if Effect.TERMS in effects:
        # Typed for the old ones.
        clear_typed(app)
    # Documents.
    back_to_draft(app, "The LC line changed.")
    # Stored.
    app.save()
    # What happened.
    return ["The LC documents must be made again."] if had_work else []


def on_change(line: LCLine, effects: set, _user) -> list[str]:
    """Purpose:  Hook: remove what a change of the line made out of date in its LC.
    Inputs:   line - the changed line; effects - what changed; _user - unused.
    Output:   sentences.
    Errors:   none.
    Security: never called for a locked line.
    Scope:    decision D32
    """
    # Another trade or supplier.
    if Effect.MOVED in effects:
        # The draft is kept as a cancelled record.
        return ["The LC draft was removed."] if drop_draft(line, "The line moved to another trade.") else []
    # The draft.
    app = draft_of(line)
    # Nothing to clear.
    if app is None or not effects & {Effect.TERMS, Effect.VESSEL, Effect.QUOTE}:
        # No sentence.
        return []
    # Cleared.
    return clear(app, effects)


def is_open(line: LCLine) -> bool:
    """Purpose:  Say whether a line still waits for its LC number.
    Inputs:   line - the line.
    Output:   True or False; CAD never waits.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-X04
    """
    # An LC without its number.
    return not is_cad(line) and not getattr(draft_of(line), "lc_number", "")


def ready(trade) -> list[str]:
    """Purpose:  Reasons Step 5 cannot be completed yet.
    Inputs:   trade - the trade.
    Output:   sentences; empty when every line that needs an LC has one.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09; decision D33
    """
    # Lines of the trade.
    lines = lines_of(trade)
    # None.
    if not lines:
        # Nothing was planned.
        return ["No LC line is linked to this trade yet."]
    # Lines whose LC is not open yet.
    waiting = ", ".join(str(line) for line in lines if is_open(line))
    # Named.
    return [f"The LC is not issued yet for {waiting}."] if waiting else []


def finish(trade, user) -> str:
    """Purpose:  Complete Step 5 by itself once every LC is issued.
    Inputs:   trade - the trade; user - who did the last action.
    Output:   a sentence for the audit note, or an empty text.
    Errors:   none.
    Security: only through the step engine.
    Scope:    BRD S5-A09
    """
    # Not open, or something is still to be issued.
    if steps.current_step(trade) != LC_STEP or ready(trade):
        # Nothing to finish.
        return ""
    # Approved by the step engine.
    return ". " + steps.approve(trade, {"step": LC_STEP, "note": "All LCs issued"}, user)
