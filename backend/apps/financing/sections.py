"""Module: financing / Step 4 part of the trade screen.
Builds the "financing" block of TradeDetail in the Financing and Quote shapes of
frontend/src/api/types.ts: the banks and their quantities, each bank's RFQ and quote side by side,
and who submitted and approved the allocation. Unknown values are null; nothing is ranked or invented.
Scope: SOW step 4, BRD S4-D01, S4-W05, S4-W07, S4-A05, S4-F01..S4-F10, S4-M04;
       defaults Q-S4-A05-1, Q-S4-A06-2, Q-S4-M04-1
"""

from apps.core.names import display_name
from apps.core.roles import Area, can_view
from apps.financing.closed import closed_state, newest_closed
from apps.financing.cost_statement import statement_view
from apps.financing.models import BankAllocation, FinancingRequest
from apps.financing.quote_views import blank, number, quote_view, when, without_costs
from apps.financing.records import live_requests
from apps.mailbox.models import OutboundEmail
from apps.trades.models import Trade

# Screen status of each stored status.
STATUS_VIEW = {
    FinancingRequest.Status.ALLOCATION: "open",
    FinancingRequest.Status.RFQ_SENT: "open",
    FinancingRequest.Status.QUOTES_IN: "open",
    FinancingRequest.Status.SUBMITTED: "submitted",
    FinancingRequest.Status.APPROVED: "approved",
    FinancingRequest.Status.SUBSTITUTED: "closed",
}
# Rows joined to each bank line for the screen.
LINE_JOINS = ("bank", "cost_statement", "rfq_email", "quote__source_email", "quote__extraction")


def rfq_state(line: BankAllocation) -> str:
    """Purpose:  The RFQ state of one bank: none, sent, failed or received.
    Inputs:   line - the allocation line with its RFQ email and quote joined.
    Output:   the state.
    Errors:   none.
    Security: OWASP A10 - a failed send is never shown as sent.
    Scope:    BRD S4-A03 (failed RFQ not shown as sent); default Q-S4-A04-3
    """
    # The newest reply answers the newest RFQ.
    if has_reply(line):
        # Received.
        return "received"
    # Never sent.
    if line.rfq_email is None:
        # None.
        return "none"
    # Sent, or failed in the mailbox.
    return "failed" if line.rfq_email.status == OutboundEmail.Status.FAILED else "sent"


def has_reply(line: BankAllocation) -> bool:
    """Purpose:  Say whether the bank answered its newest RFQ.
    Inputs:   line - the allocation line with its RFQ email joined.
    Output:   True when a reply arrived after the newest RFQ went out, or with no RFQ at all.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A04; default Q-S4-A04-3
    """
    # No reply yet, or a reply nobody asked for through the system.
    if line.reply_at is None or line.rfq_email is None:
        # The reply alone decides.
        return line.reply_at is not None
    # A reply to an older RFQ does not answer the newest one.
    return line.reply_at >= (line.rfq_email.sent_at or line.rfq_email.created_at)


def sent_at(email: OutboundEmail) -> str | None:
    """Purpose:  When an RFQ email went out, or was queued when it has not gone yet.
    Inputs:   email - the RFQ email.
    Output:   ISO time to the minute.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-3 (send date per bank)
    """
    # Sent time, else the time the user pressed send.
    return when(email.sent_at or email.created_at)


def rfq_emails(lines: list[BankAllocation]) -> dict[str, OutboundEmail]:
    """Purpose:  The RFQ email of each bank that has one.
    Inputs:   lines - the active lines with their RFQ emails joined.
    Output:   bank id to RFQ email.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A03
    """
    # Only lines with an RFQ.
    return {str(line.bank_id): line.rfq_email for line in lines if line.rfq_email is not None}


def rfq_parts(lines: list[BankAllocation]) -> dict:
    """Purpose:  The RFQ and reply maps of the Financing shape.
    Inputs:   lines - the active lines.
    Output:   {"rfq", "rfqSentAt", "rfqMail", "rfqQty", "replyAt", "replyMail"}, each by bank id.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-3 (send date and reply state per bank)
    """
    # Bank id to RFQ email, for lines that have one.
    sent = rfq_emails(lines)
    # The RFQ maps, then the reply maps.
    return {
        "rfq": {str(line.bank_id): rfq_state(line) for line in lines},
        "rfqSentAt": {bank: sent_at(email) for bank, email in sent.items()},
        "rfqMail": {bank: f"out-{email.pk}" for bank, email in sent.items()},
    } | reply_parts(lines)


def reply_parts(lines: list[BankAllocation]) -> dict:
    """Purpose:  The quantity asked for and the newest reply of each bank.
    Inputs:   lines - the active lines.
    Output:   {"rfqQty", "replyAt", "replyMail", "costStatement"}, each by bank id; null when not known.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S4-A04-3, Q-S4-A06-2, Q-S4-D04-1
    """
    # One map per value.
    return {
        "rfqQty": {str(line.bank_id): number(line.rfq_mt) for line in lines},
        "replyAt": {str(line.bank_id): when(line.reply_at) for line in lines},
        "replyMail": {str(line.bank_id): reply_mail(line) for line in lines},
        "costStatement": {str(line.bank_id): statement_view(line) for line in lines},
    }


def reply_mail(line: BankAllocation) -> str | None:
    """Purpose:  The mailbox id of a bank's newest reply.
    Inputs:   line - the allocation line.
    Output:   "in-<id>", or None without a reply email.
    Errors:   none.
    Security: the mailbox API checks the financing view right itself.
    Scope:    default Q-S4-A04-3
    """
    # Shown also when the reply's values are not used.
    return f"in-{line.reply_email_id}" if line.reply_email_id else None


def people(request: FinancingRequest) -> dict:
    """Purpose:  Who submitted and approved the allocation, and when; only the known values.
    Inputs:   request - the request with its users joined.
    Output:   the optional Financing fields that are set.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W06 (approval saved with the user and the time); default Q-S4-A06-1
    """
    # Every optional value.
    parts = {
        "preparedBy": display_name(request.submitted_by),
        "submittedAt": when(request.submitted_at),
        "approvedBy": display_name(request.approved_by),
        "approvedAt": when(request.approved_at),
    }
    # Optional fields are left out when unknown; the return reason is null when none.
    return {key: value for key, value in parts.items() if value} | {
        "returnReason": blank(request.return_reason)
    }


def financing_view(trade: Trade, request: FinancingRequest, lines: list | None = None) -> dict:
    """Purpose:  The Financing shape of one request, with its closed state.
    Inputs:   trade - the trade; request - the request; lines - its active lines in order, read
              here when not given.
    Output:   the Financing dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-D01, S4-W05, S4-F10, S4-A05, S4-M04
    """
    # Active lines in the order Treasury added them, unless the caller read them already.
    if lines is None:
        # One query.
        lines = list(
            BankAllocation.objects.filter(request=request, active=True)
            .select_related(*LINE_JOINS)
            .order_by("created_at", "pk")
        )
    # Screen shape.
    return (
        {
            "id": str(request.pk),
            "contractNo": blank(trade.contract_reference),
            "vessel": blank(request.nomination.vessel_name),
            "nomination": str(request.nomination_id),
            "vesselQty": number(request.vessel_mt),
            "createdAt": when(request.created_at),
            "banks": [str(line.bank_id) for line in lines],
            "alloc": {str(line.bank_id): float(line.allocated_mt) for line in lines},
            "status": STATUS_VIEW[request.status],
            "quotes": {str(line.bank_id): quote_view(line) for line in lines},
        }
        | people(request)
        | rfq_parts(lines)
        | closed_state(request)
    )


def financing_section(trade: Trade, user) -> dict:
    """Purpose:  Sections "financing" and "financings" of the trade screen.
    Inputs:   trade - the trade; user - who asks.
    Output:   {"financings": the live request of each vessel, newest first, else the newest closed one;
              "financing": the first of them, or None}; costs are null for users without the financing
              view right.
    Errors:   none.
    Security: OWASP A01 - funding codes, confirmation cost, margin and reference rate only for
              financing viewers (default Q-S6-A06-1).
    Scope:    SOW step 4; default Q-S4-A02-1
    """
    # The live requests, else the newest closed one, if any.
    requests = live_requests(trade) or list(filter(None, [newest_closed(trade)]))
    # Screen shapes.
    views = [financing_view(trade, request) for request in requests]
    # Costs only for financing viewers.
    if not can_view(user, Area.FINANCING):
        # Hidden.
        views = [without_costs(view) for view in views]
    # All of them, and the first one alone.
    return {"financing": next(iter(views), None), "financings": views}
