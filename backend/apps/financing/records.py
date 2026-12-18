"""Module: financing / financing request records.
Finds and creates the Financing Request of a trade, keeps its status in step with its RFQs and
quotes, and gives the approved bank lines to the LC step. Every function does nothing harmful when
the request does not exist, because step hooks run on every reopen of an earlier step.
Scope: SOW step 4, BRD S4-W01, S4-A01, S4-A07, S4-F10, S4-M04; defaults Q-S4-A01-1, Q-S4-M04-1
"""

from django.db.models import Sum
from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.errors import NotFound
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.trades.models import Trade
from apps.trades.steps import must_be_open
from apps.vessels.models import VesselNomination

# Requests that still count; a substituted vessel's request is kept only for the record.
LIVE = (
    FinancingRequest.Status.ALLOCATION,
    FinancingRequest.Status.RFQ_SENT,
    FinancingRequest.Status.QUOTES_IN,
    FinancingRequest.Status.SUBMITTED,
    FinancingRequest.Status.APPROVED,
)
# Requests no one may change until they are returned or reopened.
LOCKED = (FinancingRequest.Status.SUBMITTED, FinancingRequest.Status.APPROVED)
# Plain refusal per locked state.
LOCKED_MESSAGES = {
    FinancingRequest.Status.SUBMITTED: "The allocation waits for approval. Return it to change it.",
    FinancingRequest.Status.APPROVED: "The allocation is approved. Reopen it to change it.",
}


def live_request(trade: Trade) -> FinancingRequest | None:
    """Purpose:  The trade's current Financing Request, if any.
    Inputs:   trade - the trade.
    Output:   the newest request that is not closed for a substituted vessel, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F10, S4-M04
    """
    # Newest live request with its vessel.
    return (
        FinancingRequest.objects.filter(trade=trade, status__in=LIVE)
        .select_related("nomination")
        .order_by("-created_at", "-pk")
        .first()
    )


def nomination_of(trade: Trade) -> VesselNomination | None:
    """Purpose:  The vessel nomination Step 3 approved for the trade.
    Inputs:   trade - the trade.
    Output:   the newest approved nomination, else the newest one not rejected, else None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A01 (request linked to the approved vessel)
    """
    # Nominations that were not turned down, newest first.
    open_ones = trade.nominations.exclude(status=VesselNomination.Status.REJECTED).order_by(
        "-created_at", "-pk"
    )
    # Approved first; Step 3 may mark it approved after this hook runs.
    return open_ones.filter(status=VesselNomination.Status.APPROVED).first() or open_ones.first()


def create_on_vessel_approval(trade: Trade, user) -> None:
    """Purpose:  Hook on Step 3 approval: create the Financing Request for the contract and vessel.
    Inputs:   trade - the trade; user - who approved Step 3.
    Output:   none.
    Errors:   none; without a nomination nothing is created.
    Security: OWASP A09 - the new request is written to the trade's history.
    Scope:    BRD S4-W01, S4-A01; default Q-S4-A01-1 (Step 3 opens only after Step 2, so contract
              and vessel are both approved here); default Q-S4-M04-1 (vessel substitution)
    """
    # The approved vessel.
    nomination = nomination_of(trade)
    # Nothing to link to.
    if nomination is None:
        # Done.
        return
    # One request per contract and vessel, however often the vessel is approved.
    request, created = FinancingRequest.objects.get_or_create(trade=trade, nomination=nomination)
    # A request for another vessel is closed and kept.
    closed = close_substituted(trade, request)
    # Audit only what changed.
    if created:
        # Plain sentence for the history.
        record_action(user, "FINANCING_REQUEST_CREATED", request, request_sentence(request, closed))


def close_substituted(trade: Trade, request: FinancingRequest) -> int:
    """Purpose:  Close the trade's live requests for any other vessel, keeping their RFQs and quotes.
    Inputs:   trade - the trade; request - the request for the approved vessel.
    Output:   the number of requests closed.
    Errors:   none.
    Security: none (nothing is deleted).
    Scope:    default Q-S4-M04-1
    """
    # Other live requests of the trade.
    others = FinancingRequest.objects.filter(trade=trade, status__in=LIVE).exclude(pk=request.pk)
    # Closed for the record, with the time it was closed.
    return others.update(status=FinancingRequest.Status.SUBSTITUTED, closed_at=timezone.now())


def request_sentence(request: FinancingRequest, closed: int) -> str:
    """Purpose:  The audit sentence for a new Financing Request.
    Inputs:   request - the new request; closed - how many earlier requests were closed.
    Output:   the sentence.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A08
    """
    # Vessel named as written.
    sentence = f"Financing request created for vessel {request.nomination.vessel_name}"
    # Mention a substitution.
    return sentence + (" (earlier vessel's request closed as substituted)" if closed else "")


def refresh_status(request: FinancingRequest) -> None:
    """Purpose:  Set an unapproved request's status from its RFQs and quotes.
    Inputs:   request - the request.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A03, S4-A04
    """
    # Lines of the request.
    lines = BankAllocation.objects.filter(request=request)
    # Quotes in, else RFQs sent, else waiting for the allocation.
    if BankQuote.objects.filter(allocation__request=request).exists():
        # At least one reply.
        request.status = FinancingRequest.Status.QUOTES_IN
    else:
        # RFQs out or not yet.
        request.status = (
            FinancingRequest.Status.RFQ_SENT
            if lines.filter(rfq_email__isnull=False).exists()
            else FinancingRequest.Status.ALLOCATION
        )
    # Save one column.
    request.save(update_fields=["status", "updated_at"])


def unlock_on_reopen(trade: Trade, _user) -> None:
    """Purpose:  Hook on reopening Step 4 or an earlier step: open a submitted or approved allocation again.
    Inputs:   trade - the trade; _user - unused (the engine audits the reopen).
    Output:   none.
    Errors:   none; a trade without a request is left alone.
    Security: none (values are kept, only the lock is lifted).
    Scope:    BRD S4-A06; default Q-S4-A07-1 (an approved allocation can be reopened)
    """
    # The request, if any.
    request = live_request(trade)
    # Only a submitted or approved request is locked.
    if request is None or request.status not in LOCKED:
        # Nothing to unlock.
        return
    # The approval no longer stands.
    request.submitted_by = request.approved_by = request.submitted_at = request.approved_at = None
    # Save the cleared approval; the status follows.
    request.save(update_fields=["submitted_by", "approved_by", "submitted_at", "approved_at"])
    # Back to the state its RFQs and quotes give.
    refresh_status(request)
    # Quotes are open for review again.
    BankQuote.objects.filter(allocation__request=request).update(status=BankQuote.Status.RECEIVED)


def allocated_total(request: FinancingRequest):
    """Purpose:  The total quantity allocated across the request's banks.
    Inputs:   request - the request.
    Output:   the total in MT as a Decimal (0 when nothing is allocated).
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F09
    """
    # One aggregate query.
    lines = BankAllocation.objects.filter(request=request, active=True)
    # Removed banks do not count.
    return lines.aggregate(total=Sum("allocated_mt"))["total"] or 0


def approved_lines(trade: Trade) -> list[BankAllocation]:
    """Purpose:  The approved bank lines the LC step uses: bank, quantity and accepted quote.
    Inputs:   trade - the trade.
    Output:   allocation rows with quantity above zero, with bank and quote joined; empty when the
              allocation is not approved.
    Errors:   none.
    Security: OWASP A04 - nothing unapproved is offered to the LC step.
    Scope:    BRD S4-W07, S4-W08, S4-A07
    """
    # The request.
    request = live_request(trade)
    # Only an approved allocation flows on.
    if request is None or request.status != FinancingRequest.Status.APPROVED:
        # Nothing yet.
        return []
    # Approved lines in bank order.
    return list(
        BankAllocation.objects.filter(request=request, active=True, allocated_mt__gt=0)
        .select_related("bank", "quote")
        .order_by("bank__name")
    )


def open_request(trade: Trade) -> FinancingRequest:
    """Purpose:  The request a Step 4 command changes, while Step 4 is open and the split is not locked.
    Inputs:   trade - the trade.
    Output:   the live request.
    Errors:   InvalidTransition (409) when the allocation is submitted, approved, or Step 4 is not
              open; NotFound when the trade has no request.
    Security: OWASP A04 - nothing changes while it waits for approval or after approval.
    Scope:    BRD S4-A02, S4-A06; default Q-S4-A06-1
    """
    # The request, if any.
    request = live_request(trade)
    # A locked split is said first, in plain words.
    if request is not None and request.status in LOCKED:
        # 409.
        refuse(LOCKED_MESSAGES[request.status], code="ALLOCATION_LOCKED")
    # Only while Step 4 is the open step.
    must_be_open(trade, 4)
    # No request yet.
    if request is None:
        # 404.
        raise NotFound(code="FINANCING_NOT_FOUND", message="There is no financing request for this trade.")
    # The request.
    return request
