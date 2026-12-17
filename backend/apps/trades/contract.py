"""Module: trades / Step 2 Sales Contract service.
Links an arriving contract to its trade, compares it with the Trade Confirmation field by field,
lets the user accept variances or validate lines, and approves it into the vessel stage.
Scope: SOW step 2
"""

from django.db import transaction
from django.db.models import Q

from apps.core.audit import record_action
from apps.core.errors import ValidationFailed
from apps.core.roles import Area, require_change
from apps.core.workflow import Transition, Workflow
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.review import labels_of, values_of
from apps.trades.apply import apply_values
from apps.trades.confirmation import close_extraction
from apps.trades.models import ReconciliationLine, ReviewStatus, SalesContract, Stage, Trade
from apps.trades.reconcile import compare
from apps.trades.values import first_number

# Step 2 actions as data.
CONTRACT_FLOW = Workflow(
    "CONTRACT",
    {
        "approve": Transition(frozenset({ReviewStatus.PENDING}), ReviewStatus.CONFIRMED, Area.SALES_CONTRACT),
        "reject": Transition(frozenset({ReviewStatus.PENDING}), ReviewStatus.REJECTED, Area.SALES_CONTRACT),
    },
)


def waiting_trades():
    """Purpose:  Trades whose confirmation is done and that wait for a (new) contract.
    Inputs:   none.
    Output:   queryset of trades at the contract stage with no contract or a rejected one.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Contract stage, and no contract or a rejected one.
    return Trade.objects.filter(stage=Stage.CONTRACT).filter(
        Q(contract__isnull=True) | Q(contract__status=ReviewStatus.REJECTED)
    )


def find_trade_for(values: dict[str, str]) -> Trade | None:
    """Purpose:  Find the trade a new contract belongs to.
    Inputs:   values - values read from the contract.
    Output:   the trade, or None when no waiting trade fits.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2 (linked to Trade Confirmation, default flow)
    """
    # Reference first: some sellers quote the broker's TC number.
    reference = values.get("contract_no", "")
    # Exact reference match.
    by_reference = waiting_trades().filter(tc_reference__iexact=reference).first() if reference else None
    # Otherwise same seller start and same quantity.
    seller_start = " ".join(values.get("seller", "").split()[:2])
    # Quantity as a number.
    quantity = first_number(values.get("quantity", ""))
    # Seller and quantity together identify the trade.
    by_terms = waiting_trades().filter(seller_name__istartswith=seller_start, quantity_mt=quantity).first()
    # Reference wins over terms.
    return by_reference or (by_terms if seller_start and quantity else None)


def reconcile(contract: SalesContract) -> list[ReconciliationLine]:
    """Purpose:  Compare the contract with the trade's confirmation and store the lines.
    Inputs:   contract - the linked contract.
    Output:   the stored lines.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2 (TC vs SC field comparison)
    """
    # Confirmation extraction of the trade.
    tc_extraction = getattr(contract.trade, "confirmation", None) and contract.trade.confirmation.extraction
    # Values on both sides.
    tc_values = values_of(tc_extraction) if tc_extraction else {}
    # Contract values.
    sc_values = values_of(contract.extraction)
    # Comparison in contract screen order.
    lines = compare(tc_values, sc_values, labels_of(contract.extraction))
    # Replace earlier lines (a re-run after edits).
    contract.reconciliation.all().delete()
    # Store the new lines.
    return ReconciliationLine.objects.bulk_create(
        ReconciliationLine(contract=contract, **line.__dict__) for line in lines
    )


def on_sales_contract(extraction: Extraction, trade: Trade | None = None) -> SalesContract:
    """Purpose:  Create the contract record for a new contract extraction.
    Inputs:   extraction - the saved contract extraction; trade - known trade for a manual upload.
    Output:   the new contract.
    Errors:   none beyond database errors.
    Security: OWASP A09 - system action audited.
    Scope:    SOW step 2
    """
    # Trade given, or found from the values.
    trade = trade or find_trade_for(values_of(extraction))
    # Linked when a confirmed trade exists, manual otherwise.
    source = SalesContract.Source.LINKED if trade else SalesContract.Source.MANUAL
    # All rows together.
    with transaction.atomic():
        # A contract with no trade starts its own trade at stage 2.
        trade = trade or Trade.objects.create(stage=Stage.CONTRACT)
        # A corrected contract replaces a rejected one; the audit trail keeps the history.
        SalesContract.objects.filter(trade=trade, status=ReviewStatus.REJECTED).delete()
        # Contract row.
        contract = SalesContract.objects.create(trade=trade, extraction=extraction, source=source)
        # Comparison only for linked contracts.
        if source == SalesContract.Source.LINKED:
            # Stored lines.
            reconcile(contract)
        # Audit the system action.
        record_action(None, "CONTRACT_RECEIVED", trade, source)
    # New contract.
    return contract


def accept_variance(line: ReconciliationLine, user) -> ReconciliationLine:
    """Purpose:  Record that the user accepts a variance between confirmation and contract.
    Inputs:   line - the variance line; user - Trade team member.
    Output:   the saved line.
    Errors:   AccessDenied.
    Security: OWASP A01 role check; A09 audit.
    Scope:    SOW step 2
    """
    # Same right as approving the contract.
    require_change(user, Area.SALES_CONTRACT)
    # Mark accepted.
    line.is_accepted = True
    # Line and audit together.
    with transaction.atomic():
        # Save the flag.
        line.save(update_fields=["is_accepted"])
        # Audit names the field.
        record_action(user, "VARIANCE_ACCEPTED", line.contract, line.key)
    # Saved line.
    return line


def check_ready(contract: SalesContract) -> None:
    """Purpose:  Stop approval while a variance is open or a manual line is unreviewed.
    Inputs:   contract - the contract.
    Output:   none.
    Errors:   ValidationFailed naming what is still open.
    Security: none.
    Scope:    SOW step 2
    """
    # Variances not yet accepted.
    open_variances = contract.reconciliation.filter(
        outcome=ReconciliationLine.Outcome.VARIANCE, is_accepted=False
    )
    # Linked flow: every variance needs a decision.
    if open_variances.exists():
        # Name the count.
        raise ValidationFailed(
            code="CONTRACT_VARIANCE_OPEN", message="Accept or correct every variance first."
        )
    # Manual flow: every line needs a decision.
    if (
        contract.source == SalesContract.Source.MANUAL
        and contract.extraction.fields.filter(review=ExtractedField.Review.PENDING).exists()
    ):
        # Name the rule.
        raise ValidationFailed(
            code="CONTRACT_LINES_OPEN", message="Approve, edit or reject every line first."
        )


def approve(contract: SalesContract, user) -> SalesContract:
    """Purpose:  Approve the contract, copy its values onto the trade and move it to the vessel stage.
    Inputs:   contract - the pending contract; user - Trade team member.
    Output:   the approved contract.
    Errors:   AccessDenied, InvalidTransition, ValidationFailed.
    Security: OWASP A01 via the workflow; A09 audit.
    Scope:    SOW step 2 ("marked as confirmed ... available for further processing")
    """
    # Nothing left open.
    check_ready(contract)
    # All changes together.
    with transaction.atomic():
        # Status move with role check and audit.
        CONTRACT_FLOW.apply(contract, "approve", user)
        # Contract values win over confirmation values.
        values = values_of(contract.extraction)
        # Copy them onto the trade.
        trade = apply_values(contract.trade, values)
        # Seller's contract number.
        trade.contract_reference = values.get("contract_no", trade.contract_reference)[:80]
        # Next stage.
        trade.stage = Stage.VESSEL
        # Save the trade.
        trade.save()
        # Close the extraction.
        close_extraction(contract.extraction, Extraction.Status.CONFIRMED, user)
    # Approved contract.
    return contract


def reject(contract: SalesContract, user, reason: str = "") -> SalesContract:
    """Purpose:  Reject the contract; the seller must send a corrected one.
    Inputs:   contract - the pending contract; user - Trade team member; reason - short note.
    Output:   the rejected contract.
    Errors:   AccessDenied, InvalidTransition.
    Security: OWASP A01 via the workflow; A09 audit.
    Scope:    SOW step 2
    """
    # Both changes together.
    with transaction.atomic():
        # Status move with role check and audit.
        CONTRACT_FLOW.apply(contract, "reject", user, reason[:300])
        # Close the extraction.
        close_extraction(contract.extraction, Extraction.Status.REJECTED, user)
    # Rejected contract.
    return contract
