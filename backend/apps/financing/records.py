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
    """Purpose:  The trade's newest Financing Request, if any.
    Inputs:   trade - the trade.
    Output:   the newest request that is not closed for a substituted vessel, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F10, S4-M04
    """
    # Newest of the live ones.
    return next(iter(live_requests(trade)), None)


def live_requests(trade: Trade) -> list[FinancingRequest]:
    """Purpose:  The trade's live Financing Requests: one for each vessel of the contract.
    Inputs:   trade - the trade.
    Output:   the requests that are not closed for a substituted vessel, newest first, with their vessel.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F10; default Q-S4-A02-1
    """
    # One query.
    live = FinancingRequest.objects.filter(trade=trade, status__in=LIVE).select_related("nomination")
    # Newest first.
    return list(live.order_by("-created_at", "-pk"))


def approved_vessels(trade: Trade) -> list[VesselNomination]:
    """Purpose:  The vessel nominations Step 3 approved for the trade.
    Inputs:   trade - the trade.
    Output:   the approved nominations, oldest first; else the newest one not rejected; else none.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A01 (request linked to the approved vessel); default Q-S4-A02-1
    """
    # Nominations that were not turned down, newest first.
    open_ones = trade.nominations.exclude(status=VesselNomination.Status.REJECTED).order_by(
        "-created_at", "-pk"
    )
    # Approved first; Step 3 may mark it approved after this hook runs.
    approved = open_ones.filter(status=VesselNomination.Status.APPROVED)
    # Oldest first, so the requests are made in the order of the nominations.
    return list(approved)[::-1] or list(open_ones[:1])


def create_on_vessel_approval(trade: Trade, user) -> None:
    """Purpose:  Hook on Step 3 approval: create the Financing Request for the contract and each vessel.
    Inputs:   trade - the trade; user - who approved Step 3.
    Output:   none.
    Errors:   none; without a nomination nothing is created.
    Security: OWASP A09 - the new request is written to the trade's history.
    Scope:    BRD S4-W01, S4-A01; default Q-S4-A01-1 (Step 3 opens only after Step 2, so contract
              and vessel are both approved here); defaults Q-S4-M04-1 (vessel substitution), Q-S4-A02-1
    """
    # The approved vessels.
    vessels = approved_vessels(trade)
    # Nothing to link to.
    if not vessels:
        # Done.
        return
    # A request for a vessel that is not approved any more is closed and kept.
    closed = close_substituted(trade, vessels)
    # One request per contract and vessel, however often the vessel is approved.
    for nomination in vessels:
        # New, or the one made earlier.
        request, created = FinancingRequest.objects.get_or_create(trade=trade, nomination=nomination)
        # Audit only what changed.
        if created:
            # Plain sentence for the history.
            record_action(user, "FINANCING_REQUEST_CREATED", request, request_sentence(request, closed))
        # A vessel that came back beside the other one has its closed request opened again.
        open_again(request)


def open_again(request: FinancingRequest) -> None:
    """Purpose:  Open the closed request of a vessel that a user put back on the contract.
    Inputs:   request - the request of an approved vessel.
    Output:   none.
    Errors:   none.
    Security: none (its RFQs and quotes were kept).
    Scope:    default Q-S4-A02-1
    """
    # Only a closed one.
    if request.status != FinancingRequest.Status.SUBSTITUTED:
        # Nothing to do.
        return
    # Not closed any more.
    request.closed_at = None
    # Save one column; the status follows.
    request.save(update_fields=["closed_at"])
    # From its RFQs and quotes.
    refresh_status(request)


def close_substituted(trade: Trade, vessels: list[VesselNomination]) -> int:
    """Purpose:  Close the trade's live requests for any other vessel, keeping their RFQs and quotes.
    Inputs:   trade - the trade; vessels - the approved vessels.
    Output:   the number of requests closed.
    Errors:   none.
    Security: none (nothing is deleted).
    Scope:    default Q-S4-M04-1
    """
    # Other live requests of the trade.
    others = FinancingRequest.objects.filter(trade=trade, status__in=LIVE).exclude(nomination__in=vessels)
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
    # Only a submitted or approved request is locked; every vessel's request opens.
    for request in FinancingRequest.objects.filter(trade=trade, status__in=LOCKED):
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


def open_requests(trade: Trade) -> list[FinancingRequest]:
    """Purpose:  The requests of a trade while Step 4 is open and the split is not locked.
    Inputs:   trade - the trade.
    Output:   the live requests, newest first; at least one.
    Errors:   InvalidTransition (409) when the allocation is submitted, approved, or Step 4 is not
              open; NotFound when the trade has no request.
    Security: OWASP A04 - nothing changes while it waits for approval or after approval.
    Scope:    BRD S4-A02, S4-A06; defaults Q-S4-A06-1, Q-S4-A02-1
    """
    # The live requests; they are submitted and approved together.
    requests = live_requests(trade)
    # A locked split is said first, in plain words.
    for request in requests:
        # Submitted or approved.
        if request.status in LOCKED:
            # 409.
            refuse(LOCKED_MESSAGES[request.status], code="ALLOCATION_LOCKED")
    # Only while Step 4 is the open step.
    must_be_open(trade, 4)
    # No request yet.
    if not requests:
        # 404.
        raise NotFound(code="FINANCING_NOT_FOUND", message="There is no financing request for this trade.")
    # The requests.
    return requests


def open_request(trade: Trade, body: dict) -> FinancingRequest:
    """Purpose:  The request a Step 4 command changes.
    Inputs:   trade - the trade; body - the command, with "request" (its id) when there are several.
    Output:   the live request.
    Errors:   see open_requests; InvalidTransition when there are several and none, or another one, is
              named.
    Security: OWASP A01 - only this trade's requests; A04 - never a guess between two vessels.
    Scope:    BRD S4-A02, S4-A06; default Q-S4-A02-1
    """
    # Live requests.
    requests = open_requests(trade)
    # The id named, if any.
    named = str(body.get("request") or "")
    # Those the command can mean.
    fits = [request for request in requests if named in ("", str(request.pk))]
    # Several without a name, or a name that is not here.
    if len(fits) != 1:
        # 409.
        refuse("Choose the vessel whose financing request you want to change.", code="REQUEST_NOT_NAMED")
    # That one.
    return fits[0]
