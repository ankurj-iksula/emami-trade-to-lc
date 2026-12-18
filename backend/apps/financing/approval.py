"""Module: financing / submission, approval, return and reopening of the bank allocation.
One Treasury user submits the allocation; a user who neither submitted it nor entered or changed the
split or a quote approves it (four eyes). Approval goes
through the step engine (steps.approve), and its checks live in the Step 4 readiness function and
approval hook, so approveAllocation and a plain approveStep 4 obey the same rules.
Scope: SOW step 4, BRD S4-W06, S4-W07, S4-A06, S4-A07, S4-M03;
       defaults Q-S4-A06-1, Q-S4-A07-1, Q9, Q-S4-F03-1, Q-S4-F08-1 in docs/OPEN_QUESTIONS.md
"""

from django.utils import timezone

from apps.core.engines.commands import refuse
from apps.core.models import AuditEntry
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.financing.allocation import mt
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.records import live_request, live_requests, open_requests, refresh_status
from apps.financing.split_checks import split_open
from apps.trades import steps
from apps.trades.models import Trade

# Audit actions of the commands that enter or change the split or a quote (apps/financing/wiring.py).
EDIT_ACTIONS = (
    "CMD_addAllocationBank",
    "CMD_removeAllocationBank",
    "CMD_setAllocation",
    "CMD_setVesselQuantity",
    "CMD_editQuote",
    "CMD_setCostStatement",
)


def editors_of(request: FinancingRequest) -> set[int]:
    """Purpose:  The users who entered or changed the split or a quote of a financing request.
    Inputs:   request - the financing request.
    Output:   user ids.
    Errors:   none.
    Security: OWASP A04 four eyes - read from the audit trail, which users cannot change.
    Scope:    BRD S4-A06; default Q-S4-A06-1
    """
    # Edit commands on the trade since this request was opened, by anyone.
    rows = AuditEntry.objects.filter(
        record_type="trades.Trade",
        record_id=str(request.trade_id),
        action__in=EDIT_ACTIONS,
        created_at__gte=request.created_at,
        actor__isnull=False,
    )
    # Their users.
    return set(rows.values_list("actor_id", flat=True))


def summary(request: FinancingRequest) -> str:
    """Purpose:  The split in one line for the audit trail, for example "2,000 MT Bank A, 3,000 MT Bank B".
    Inputs:   request - the request.
    Output:   the text.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A08
    """
    # Lines with a quantity, by bank name.
    lines = BankAllocation.objects.filter(request=request, active=True, allocated_mt__gt=0).select_related(
        "bank"
    )
    # One part per bank.
    return ", ".join(f"{mt(line.allocated_mt)} MT {line.bank.name}" for line in lines.order_by("bank__name"))


def submit(trade: Trade, _body: dict, user) -> str:
    """Purpose:  Command submitAllocation: send the checked split for a second user's approval.
    Inputs:   trade; _body - unused; user - who submits.
    Output:   audit sentence.
    Errors:   InvalidTransition with the open reasons, or when locked or Step 4 is closed; NotFound.
    Security: OWASP A04 - the split and quotes are checked before submission.
    Scope:    BRD S4-A06; defaults Q-S4-A06-1, Q9, Q-S4-F03-1, Q-S4-F08-1
    """
    # Open requests: one for each vessel, submitted together.
    requests = open_requests(trade)
    # Same checks as approval.
    reasons = split_open(trade, requests)
    # Refuse with every reason.
    if reasons:
        # 409.
        refuse(" ".join(reasons), code="ALLOCATION_NOT_READY")
    # Each request.
    for request in requests:
        # Waiting for a second user.
        request.status, request.submitted_by, request.submitted_at = (
            FinancingRequest.Status.SUBMITTED,
            user,
            timezone.now(),
        )
        # A new submission clears the last return reason.
        request.return_reason = ""
        # Save.
        request.save()
    # Audit sentence.
    return f"Submitted the bank allocation for approval: {'; '.join(summary(item) for item in requests)}"


def ready(trade: Trade) -> list[str]:
    """Purpose:  Reasons Step 4 cannot be approved yet (step engine readiness check).
    Inputs:   trade - the trade.
    Output:   reasons; empty when ready.
    Errors:   none.
    Security: OWASP A04 - one check for approveAllocation and approveStep 4.
    Scope:    BRD S4-W06, S4-A06; defaults Q-S4-A06-1, Q9, Q-S4-F03-1, Q-S4-F08-1
    """
    # The live requests.
    requests = live_requests(trade)
    # Split and quotes, checked again (a quote may have expired since submission).
    reasons = split_open(trade, requests)
    # Only a submitted allocation can be approved.
    if any(request.status != FinancingRequest.Status.SUBMITTED for request in requests):
        # Plain reason.
        reasons.append("Submit the allocation for approval first.")
    # All reasons.
    return reasons


def approved(trade: Trade, user) -> None:
    """Purpose:  Hook on Step 4 approval: check the second user, then mark every request approved.
    Inputs:   trade - the trade; user - who approves.
    Output:   none.
    Errors:   InvalidTransition (409) when the approver submitted it, or entered or changed the split or
              a quote; the step engine's transaction then undoes the whole approval.
    Security: OWASP A01 - four eyes on the bank split.
    Scope:    BRD S4-W06, S4-A06, S4-M03; default Q-S4-A06-1
    """
    # One request for each vessel.
    for request in live_requests(trade):
        # A refusal for one undoes all.
        approve_request(request, user)


def approve_request(request: FinancingRequest, user) -> None:
    """Purpose:  Mark one submitted request approved by a second user.
    Inputs:   request - the request; user - who approves.
    Output:   none.
    Errors:   InvalidTransition (409), see approved.
    Security: OWASP A01 - four eyes on the bank split.
    Scope:    BRD S4-W06, S4-A06; default Q-S4-A06-1
    """
    # The approver must not have submitted or changed it.
    if user.pk in editors_of(request) | {request.submitted_by_id}:
        # Plain sentence.
        refuse(
            "A different user must approve the allocation. You entered, changed or submitted it.",
            code="SAME_USER",
        )
    # Approved by this user now.
    request.status, request.approved_by, request.approved_at = (
        FinancingRequest.Status.APPROVED,
        user,
        timezone.now(),
    )
    # Save.
    request.save()
    # Quotes of the approved lines are accepted, and their readings closed.
    accept_quotes(request, user)


def accept_quotes(request: FinancingRequest, user) -> None:
    """Purpose:  Mark the quotes of the approved lines accepted and close their readings.
    Inputs:   request - the approved request; user - who approved.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the reviewer is kept on each reading.
    Scope:    BRD S4-A06, S4-A07
    """
    # Quotes of active lines with a quantity.
    quotes = BankQuote.objects.filter(
        allocation__request=request, allocation__active=True, allocation__allocated_mt__gt=0
    )
    # Accepted.
    quotes.update(status=BankQuote.Status.ACCEPTED)
    # Readings closed with the approver.
    for quote in quotes.select_related("extraction"):
        # Hand-typed quotes have no reading; the engine skips them.
        review.close(quote.extraction, Extraction.Status.CONFIRMED, user)


def approve(trade: Trade, _body: dict, user) -> str:
    """Purpose:  Command approveAllocation: the second user approves Step 4 through the step engine.
    Inputs:   trade; _body - unused; user - the approver.
    Output:   audit sentence.
    Errors:   InvalidTransition with the open reasons, or when the approver submitted it.
    Security: OWASP A01 and A04 - the same path as approveStep 4.
    Scope:    BRD S4-W06, S4-A06; default Q-S4-A06-1
    """
    # One approval path; the note shows on the step.
    sentence = steps.approve(trade, {"step": 4, "note": "Bank allocation approved"}, user)
    # Audit sentence.
    return f"{sentence}: bank allocation approved"


def submitted_requests(trade: Trade) -> list[FinancingRequest]:
    """Purpose:  The requests a returnAllocation command is about: submitted and on the open Step 4.
    Inputs:   trade - the trade.
    Output:   the requests, at least one.
    Errors:   InvalidTransition when Step 4 is closed or nothing waits for approval.
    Security: OWASP A04.
    Scope:    default Q-S4-A06-1
    """
    # Step 4 must be open.
    steps.must_be_open(trade, 4)
    # Submitted ones.
    found = [item for item in live_requests(trade) if item.status == FinancingRequest.Status.SUBMITTED]
    # None.
    if not found:
        # 409.
        refuse("No allocation is waiting for approval.", code="ALLOCATION_NOT_SUBMITTED")
    # Found.
    return found


def return_allocation(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command returnAllocation: send a submitted allocation back to Treasury with a reason.
    Inputs:   trade; body {"reason"}; _user - unused (the engine audits the return).
    Output:   audit sentence.
    Errors:   InvalidTransition; ValidationFailed without a reason.
    Security: OWASP A09 - the reason is kept on the request and in the audit trail.
    Scope:    BRD S4-A06; default Q-S4-A06-1
    """
    # Submitted requests and reason.
    requests, reason = submitted_requests(trade), steps.reason_of(body)
    # Each of them.
    for request in requests:
        # Open again, with the reason shown.
        request.return_reason, request.submitted_by, request.submitted_at = reason, None, None
        # Save.
        request.save(update_fields=["return_reason", "submitted_by", "submitted_at", "updated_at"])
        # Status from its RFQs and quotes.
        refresh_status(request)
    # Audit sentence.
    return f"Returned the bank allocation: {reason}"


def reopen_allocation(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command reopenAllocation: reopen an approved allocation through the step engine.
    Inputs:   trade; body {"reason"}; user - who reopens.
    Output:   audit sentence.
    Errors:   InvalidTransition when the allocation is not approved; ValidationFailed without a reason.
    Security: OWASP A09 - the reason is kept.
    Scope:    default Q-S4-A07-1 (LC drafts are put on hold by Step 5's reopen hook)
    """
    # The request.
    request = live_request(trade)
    # Only an approved allocation.
    if request is None or request.status != FinancingRequest.Status.APPROVED:
        # 409.
        refuse("Only an approved allocation can be reopened.", code="ALLOCATION_NOT_APPROVED")
    # Step 4 opens again; every later step's reopen hook runs (Step 5 puts LC drafts on hold).
    return steps.reopen(trade, {"step": 4, "reason": body.get("reason", "")}, user)
