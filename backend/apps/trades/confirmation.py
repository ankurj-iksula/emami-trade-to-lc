"""Module: trades / Step 1 Trade Confirmation service.
Creates a trade when a Trade Confirmation arrives, and confirms or rejects it after review.
Confirming copies the reviewed values onto the trade and moves it to the contract stage.
Scope: SOW step 1
"""

from django.db import transaction

from apps.core.audit import record_action
from apps.core.roles import Area
from apps.core.workflow import Transition, Workflow
from apps.extraction.models import Extraction
from apps.extraction.review import close, values_of
from apps.trades.apply import apply_values
from apps.trades.models import ReviewStatus, Stage, Trade, TradeConfirmation

# Step 1 actions as data.
CONFIRMATION_FLOW = Workflow(
    "TC",
    {
        "confirm": Transition(
            frozenset({ReviewStatus.PENDING}), ReviewStatus.CONFIRMED, Area.TRADE_CONFIRMATION
        ),
        "reject": Transition(
            frozenset({ReviewStatus.PENDING}), ReviewStatus.REJECTED, Area.TRADE_CONFIRMATION
        ),
    },
)


def find_duplicate(reference: str) -> Trade | None:
    """Purpose:  Find a live trade that already has this Trade Confirmation reference.
    Inputs:   reference - the TC reference read from the document.
    Output:   the existing trade, or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 1 (exception: duplicate confirmation)
    """
    # No reference, no duplicate check.
    if not reference:
        # Nothing to compare.
        return None
    # Same reference on a trade whose confirmation was not rejected.
    return (
        Trade.objects.filter(tc_reference__iexact=reference)
        .exclude(confirmation__status=ReviewStatus.REJECTED)
        .first()
    )


def on_trade_confirmation(extraction: Extraction) -> TradeConfirmation | None:
    """Purpose:  Create a trade and its pending confirmation from a new TC extraction.
    Inputs:   extraction - the saved TC extraction.
    Output:   the new confirmation, or None when it duplicates a live trade.
    Errors:   none beyond database errors.
    Security: OWASP A09 - the system's action is audited (actor empty).
    Scope:    SOW step 1
    """
    # Reference as read.
    reference = values_of(extraction).get("contract_no", "")[:80]
    # Duplicate confirmations do not create a second trade.
    duplicate = find_duplicate(reference)
    # Record the duplicate on the existing trade and stop.
    if duplicate:
        # Audit shows the user why no new trade appeared.
        record_action(None, "TC_DUPLICATE_RECEIVED", duplicate, f"extraction {extraction.pk}")
        # No new confirmation.
        return None
    # Trade and confirmation together.
    with transaction.atomic():
        # New trade at stage 1.
        trade = Trade.objects.create(tc_reference=reference, stage=Stage.CONFIRMATION)
        # Pending confirmation.
        confirmation = TradeConfirmation.objects.create(trade=trade, extraction=extraction)
        # Audit the system action.
        record_action(None, "TC_RECEIVED", trade)
    # New confirmation.
    return confirmation


def confirm(confirmation: TradeConfirmation, user) -> TradeConfirmation:
    """Purpose:  Confirm a reviewed Trade Confirmation and move the trade to the contract stage.
    Inputs:   confirmation - the pending confirmation; user - Trade team member.
    Output:   the confirmed confirmation.
    Errors:   AccessDenied, InvalidTransition.
    Security: OWASP A01 via the workflow; A09 audit.
    Scope:    SOW step 1 ("trade moves to Contract stage")
    """
    # All changes together.
    with transaction.atomic():
        # Status move with role check and audit.
        CONFIRMATION_FLOW.apply(confirmation, "confirm", user)
        # Reviewed values.
        values = values_of(confirmation.extraction) if confirmation.extraction else {}
        # Copy them onto the trade.
        trade = apply_values(confirmation.trade, values)
        # Reference may have been corrected in review.
        trade.tc_reference = values.get("contract_no", trade.tc_reference)[:80]
        # Next stage.
        trade.stage = Stage.CONTRACT
        # Save the trade.
        trade.save()
        # Close the extraction.
        close_extraction(confirmation.extraction, Extraction.Status.CONFIRMED, user)
    # Confirmed record.
    return confirmation


def reject(confirmation: TradeConfirmation, user, reason: str = "") -> TradeConfirmation:
    """Purpose:  Reject a Trade Confirmation; the trade stays at stage 1 for the record.
    Inputs:   confirmation - the pending confirmation; user - Trade team member; reason - short note.
    Output:   the rejected confirmation.
    Errors:   AccessDenied, InvalidTransition.
    Security: OWASP A01 via the workflow; A09 audit with the reason.
    Scope:    SOW step 1
    """
    # Both changes together.
    with transaction.atomic():
        # Status move with role check and audit.
        CONFIRMATION_FLOW.apply(confirmation, "reject", user, reason[:300])
        # Close the extraction.
        close_extraction(confirmation.extraction, Extraction.Status.REJECTED, user)
    # Rejected record.
    return confirmation


def close_extraction(extraction: Extraction | None, status: str, user) -> None:
    """Purpose:  Close the extraction behind a step record, when there is one.
    Inputs:   extraction - the extraction or None; status - final status; user - who decided.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Manual records may have no extraction.
    if extraction:
        # Final state.
        close(extraction, status, user)
