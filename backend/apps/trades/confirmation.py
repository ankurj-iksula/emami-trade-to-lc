"""Module: trades / Step 1 Trade Confirmation.
What only Step 1 knows: a new TC makes a trade; a repeated TC number is a duplicate or a possible
revision; the user checks every field; approval copies the values onto the trade. Field changes go
through the review engine and step moves through the step engine (ADR-001).
Scope: SOW step 1, BRD S1-A01..S1-A05; defaults Q1 and Q2 in docs/OPEN_QUESTIONS.md
"""

from apps.core.audit import Change, record_action
from apps.core.engines.commands import Command, fixed_area, refuse, register
from apps.core.roles import Area
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.trades import commodity_choice, fields, revision, steps
from apps.trades.apply import apply_values
from apps.trades.detail import register_section
from apps.trades.models import ReviewStatus, Stage, Trade, TradeConfirmation


def find_live(reference: str) -> Trade | None:
    """Purpose:  Find a live trade that already has this Trade Confirmation number.
    Inputs:   reference - the TC number as read.
    Output:   the trade, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-A01 (no duplicate trades); default Q1
    """
    # No number, no match.
    if not reference:
        # Nothing to compare.
        return None
    # Same number on a trade whose confirmation was not rejected.
    return (
        Trade.objects.filter(tc_reference__iexact=reference)
        .exclude(confirmation__status=ReviewStatus.REJECTED)
        .first()
    )


def same_values(trade: Trade, extraction: Extraction) -> bool:
    """Purpose:  Say whether a repeated TC carries exactly the values of the trade's first TC.
    Inputs:   trade - the live trade; extraction - the new reading.
    Output:   True for an identical repeat.
    Errors:   none.
    Security: none.
    Scope:    default Q1 (duplicate vs revision)
    """
    # First reading of the trade.
    first = getattr(trade, "confirmation", None) and trade.confirmation.extraction
    # Compare value sets.
    return bool(first) and review.values_of(first) == review.values_of(extraction)


def on_trade_confirmation(extraction: Extraction) -> TradeConfirmation | None:
    """Purpose:  Make a trade and its pending confirmation from a new TC reading.
    Inputs:   extraction - the new TC reading.
    Output:   the new confirmation, or None for a duplicate or a possible revision.
    Errors:   none.
    Security: OWASP A09 - duplicates and revisions are written to the trade's history.
    Scope:    BRD S1-A01, S1-A02; default Q1 (never replaced automatically)
    """
    # Number as read.
    reference = review.values_of(extraction).get("contract_no", "")[:80]
    # Earlier trade with that number.
    live = find_live(reference)
    # A repeat is recorded on the earlier trade, never replaces it.
    if live:
        # An identical repeat is only noted; a different one waits for the user (default Q1).
        if same_values(live, extraction):
            # History line.
            record_action(None, "TC_DUPLICATE", live, f"Reading {extraction.pk}")
        else:
            # Held for a decision.
            revision.hold(live, "tc", extraction)
        # No new trade.
        return None
    # New trade at Step 1.
    trade = Trade.objects.create(tc_reference=reference, stage=Stage.CONFIRMATION)
    # Audit the system action.
    record_action(None, "TC_RECEIVED", trade, "Trade confirmation received")
    # Pending confirmation.
    return TradeConfirmation.objects.create(trade=trade, extraction=extraction)


def tc_reading(trade: Trade) -> Extraction | None:
    """Purpose:  The TC reading of a trade, if any.
    Inputs:   trade - the trade.
    Output:   the reading or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 1
    """
    # Confirmation may be missing for a contract-only trade.
    confirmation = getattr(trade, "confirmation", None)
    # Its reading.
    return confirmation.extraction if confirmation else None


def open_field(trade: Trade, body: dict):
    """Purpose:  The TC field a command is about, while Step 1 is open.
    Inputs:   trade - the trade; body - the command body with "key".
    Output:   the field.
    Errors:   InvalidTransition when Step 1 is closed; NotFound.
    Security: OWASP A04 - no field changes after approval.
    Scope:    SOW step 1
    """
    # Step 1 must be the open step.
    steps.must_be_open(trade, 1)
    # Field of this trade's own reading.
    return review.field_of(tc_reading(trade), body["key"])


def choose_commodity(trade: Trade, value) -> Change:
    """Purpose:  Store the Commodity Master record the user chose, while Step 1 is open.
    Inputs:   trade; value - the record's id, or "" to clear the choice.
    Output:   the Change for the audit trail.
    Errors:   InvalidTransition when Step 1 is closed; ValidationFailed for an unknown record.
    Security: OWASP A04 - no change after approval.
    Scope:    default Q-S1-F02-1
    """
    # Step 1 must be the open step.
    steps.must_be_open(trade, 1)
    # Closed readings do not change.
    review.ensure_open(tc_reading(trade))
    # Stored.
    return commodity_choice.choose(trade, value)


def countersigned(trade: Trade, _body: dict, _user) -> str:
    """Purpose:  Command countersigned: the counterparty returned the signed confirmation.
    Inputs:   trade; _body, _user - unused.
    Output:   audit sentence.
    Errors:   InvalidTransition when the trade is not waiting for a signature.
    Security: none.
    Scope:    SOW step 1 (trades confirmed by Emami)
    """
    # Only a trade waiting for a signature.
    if not trade.step_notes.pop("waiting", None):
        # Plain message.
        refuse("This trade is not waiting for a signature.")
    # Save the cleared wait.
    trade.save(update_fields=["step_notes", "updated_at"])
    # Audit sentence.
    return "Marked the trade confirmation as counter-signed"


def ready(trade: Trade) -> list[str]:
    """Purpose:  Reasons Step 1 cannot be approved yet.
    Inputs:   trade - the trade.
    Output:   reasons; empty when ready.
    Errors:   none.
    Security: OWASP A04 - approval needs every field checked by a person or read with high confidence.
    Scope:    BRD S1-A04
    """
    # The reading.
    reading = tc_reading(trade)
    # A trade with no TC, or a rejected one, cannot pass Step 1 by approval.
    if reading is None or trade.confirmation.status == ReviewStatus.REJECTED:
        # Plain reason.
        return ["There is no trade confirmation to approve: it is missing or was rejected."]
    # Any unchecked field blocks.
    reasons = [] if all_checked(reading) else ["Some fields still need your check."]
    # So does a missing choice from the master.
    if trade.commodity_master_id is None:
        # What to do.
        reasons.append("Choose the commodity from the commodity master.")
    # Every reason at once.
    return reasons


def all_checked(reading: Extraction) -> bool:
    """Purpose:  Say whether every field of the TC is checked by a person or read with high confidence.
    Inputs:   reading - the TC reading.
    Output:   True when nothing is left to check.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-A04
    """
    # Threshold once.
    high = review.high_threshold()
    # Every field.
    return all(review.is_checked(item, high) for item in reading.fields.all())


def approved(trade: Trade, user) -> None:
    """Purpose:  Hook: copy the checked values onto the trade and close the reading.
    Inputs:   trade; user - who approved.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-A04, S1-A05
    """
    # Checked values.
    values = review.values_of(tc_reading(trade))
    # Onto the trade (saved by apply_values).
    apply_values(trade, values)
    # Number may have been corrected in review.
    trade.tc_reference = values.get("contract_no", trade.tc_reference)[:80]
    # Save every copied value.
    trade.save()
    # Close the reading and the record.
    set_state(trade, ReviewStatus.CONFIRMED, Extraction.Status.CONFIRMED, user)


def set_state(trade: Trade, status: str, reading_status: str, user) -> None:
    """Purpose:  Set the confirmation's status and its reading's status together.
    Inputs:   trade; status - confirmation status; reading_status - reading status; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 1
    """
    # The record; a contract-only trade has none.
    confirmation = getattr(trade, "confirmation", None)
    # Nothing to change.
    if confirmation is None:
        # Done.
        return
    # New status.
    confirmation.status = status
    # Save it.
    confirmation.save(update_fields=["status", "updated_at"])
    # Reading follows.
    review.close(confirmation.extraction, reading_status, user)


def rejected(trade: Trade, _reason: str, user) -> None:
    """Purpose:  Hook: mark the TC and its reading rejected.
    Inputs:   trade; _reason - kept in the audit row by the engine; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-A04
    """
    # Both records.
    set_state(trade, ReviewStatus.REJECTED, Extraction.Status.REJECTED, user)


def reopened(trade: Trade, user) -> None:
    """Purpose:  Hook: open the TC and its reading for review again.
    Inputs:   trade; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-A04
    """
    # A rejected TC stays rejected.
    if getattr(trade, "confirmation", None) is None or trade.confirmation.status == ReviewStatus.REJECTED:
        # Nothing to open.
        return
    # Both records.
    set_state(trade, ReviewStatus.PENDING, Extraction.Status.READY, user)


def register_step() -> None:
    """Purpose:  Tell the engines about Step 1: its commands, rules and screen section.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration (a wiring mistake).
    Security: none.
    Scope:    ADR-001
    """
    # Area of every Step 1 command.
    area = fixed_area(Area.TRADE_CONFIRMATION)
    # TC fields are reviewed through the shared field commands.
    choices = {commodity_choice.KEY: choose_commodity}
    # With the commodity choice.
    fields.register_doc("tc", fields.ReviewedDoc(Area.TRADE_CONFIRMATION, open_field, choices))
    # A revised TC needs a new choice.
    revision.REFRESH.setdefault("tc", []).append(commodity_choice.clear)
    # Signature received.
    register(Command("countersigned", area, countersigned, (), ("S1-W06",)))
    # Step rules.
    steps.RULES[1] = steps.StepRules(
        ready=ready, on_approved=[approved], on_rejected=rejected, on_reopened=[reopened]
    )
    # Screen section.
    register_section(tc_fields)


def tc_fields(trade: Trade, _user) -> dict:
    """Purpose:  Section tcFields of the trade screen.
    Inputs:   trade; _user - unused.
    Output:   {"tcFields": list of TcField dicts}.
    Errors:   none.
    Security: none.
    Scope:    SOW step 1
    """
    # The reading.
    reading = tc_reading(trade)
    # No TC, no fields.
    if reading is None:
        # Empty list.
        return {"tcFields": []}
    # Threshold once.
    high = review.high_threshold()
    # Fields in screen order.
    rows = [review.field_view(f, high) for f in reading.fields.all()]
    # The choice from the master joins them.
    return {"tcFields": with_choice(trade, rows)}


def with_choice(trade: Trade, rows: list[dict]) -> list[dict]:
    """Purpose:  Put the choice from the Commodity Master right after the commodity as written.
    Inputs:   trade; rows - the TC fields in screen order.
    Output:   the rows with the choice; at the end when the TC has no commodity field.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F02-1
    """
    # Keys in screen order.
    keys = [row["key"] for row in rows]
    # Place after the commodity.
    at = keys.index("commodity") + 1 if "commodity" in keys else len(rows)
    # Commodity as written.
    written = rows[at - 1]["value"] if "commodity" in keys else ""
    # Choice in its place.
    return [*rows[:at], commodity_choice.field_view(trade, written), *rows[at:]]
