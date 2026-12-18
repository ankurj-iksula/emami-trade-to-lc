"""Module: lc / drafts on hold after an earlier step was approved again.
remakeLc cancels the drafts on hold (they are kept) and makes new ones. An LC application the bank
already has goes on as sent when nothing in it changed, for example when only a second vessel of the
same contract was added.
Scope: BRD S5-A03, S5-M06; defaults Q-S5-A03-1, Q-S5-A04-3, Q-S5-A05-1, Q-S4-A02-1
"""

from apps.core.engines.commands import refuse
from apps.lc.cancel import cancel
from apps.lc.drafts import approved_lines, create_drafts, draft_values, open_lines
from apps.lc.models import LCApplication
from apps.lc.packs import Status, live_of
from apps.lc.sources import live_values
from apps.trades import steps


def held_drafts(trade) -> list[LCApplication]:
    """Purpose:  The drafts of a trade that are on hold.
    Inputs:   trade - the trade.
    Output:   the drafts, at least one.
    Errors:   InvalidTransition when nothing is on hold.
    Security: none.
    Scope:    default Q-S5-A03-1
    """
    # Read before any of them changes.
    held = list(live_of(trade).filter(status=Status.ON_HOLD).select_related("bank", "trade"))
    # Nothing to remake.
    if not held:
        # Plain sentence.
        refuse("No LC draft is on hold.", code="NOTHING_ON_HOLD")
    # The drafts.
    return held


def remake_lc(trade, body: dict, _user) -> str:
    """Purpose:  Command remakeLc: cancel the drafts on hold (kept) and make new ones.
    Inputs:   trade; body {"reason"}; _user - unused.
    Output:   the audit sentence.
    Errors:   ValidationFailed without a reason; InvalidTransition when nothing is on hold.
    Security: OWASP A09 - the reason is kept; old drafts are cancelled, never deleted.
    Scope:    defaults Q-S5-A03-1, Q-S5-A04-3, Q-S5-A05-1, Q-S4-A02-1
    """
    # Step 5 only.
    steps.must_be_open(trade, 5)
    # The reason, checked by the step engine's rule.
    reason = steps.reason_of(body)
    # What happened to each draft on hold.
    done = [settle(app, reason) for app in held_drafts(trade)]
    # Nothing was cancelled and no bank line is without a draft.
    if "cancelled" not in done and not open_lines(trade):
        # Nothing to make.
        return "Nothing changed in the LCs already sent, so they go on"
    # New ones for the lines without a draft; none when a bank was taken off the allocation.
    made = create_drafts(trade) if open_lines(trade) else "No other draft is needed"
    # Both parts.
    return f"{old_sentence(done, reason)} {made}"


def old_sentence(done: list[str], reason: str) -> str:
    """Purpose:  Say what happened to the drafts that were on hold.
    Inputs:   done - "cancelled" or "kept" for each; reason - why they were remade.
    Output:   the sentence.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S5-A03-1, Q-S4-A02-1
    """
    # How many stay.
    kept = done.count("kept")
    # Cancelled ones first.
    sentence = f"Cancelled {done.count('cancelled')} LC drafts on hold ({reason})."
    # The others only when there are any.
    return sentence + (f" {kept} already sent to the bank go on unchanged." if kept else "")


def settle(app: LCApplication, reason: str) -> str:
    """Purpose:  Take one draft off hold: as sent when nothing changed, else cancelled.
    Inputs:   app - the draft on hold; reason - why the drafts are remade.
    Output:   "kept" or "cancelled".
    Errors:   none.
    Security: OWASP A04 - see is_still_right.
    Scope:    defaults Q-S5-A03-1, Q-S4-A02-1
    """
    # Something changed, or the bank does not have it.
    if not is_still_right(app):
        # Cancelled; the bank line is freed for the new draft.
        cancel(app, reason)
        # Said so.
        return "cancelled"
    # As it was before the hold.
    app.status, app.hold_reason = Status.SENT, ""
    # Save.
    app.save(update_fields=["status", "hold_reason", "updated_at"])
    # Goes on.
    return "kept"


def is_still_right(app: LCApplication) -> bool:
    """Purpose:  Say whether an LC on hold was sent to the bank and still has the right values.
    Inputs:   app - the LC on hold, with its trade.
    Output:   True when its bank line is approved again and every value is as it was sent.
    Errors:   none.
    Security: OWASP A04 - any changed value, also in a master, means a new draft.
    Scope:    default Q-S4-A02-1 (a later vessel does not cancel the LC of an earlier one)
    """
    # The approved line it was made from.
    line = approved_lines(app.trade).filter(pk=app.allocation_id).first()
    # Never sent, or no such line any more.
    if app.sent_at is None or line is None:
        # A new draft is made.
        return False
    # The locked values it would get now.
    wanted = draft_values(app.trade, line)
    # Those and every value of the documents are as sent.
    return {key: getattr(app, key) for key in wanted} == wanted and live_values(app) == app.values
