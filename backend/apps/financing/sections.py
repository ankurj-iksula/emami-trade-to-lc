"""Module: financing / Step 4 part of the trade screen.
Builds the "financing" block of TradeDetail in the Financing and Quote shapes of
frontend/src/api/types.ts: the banks and their quantities, each bank's RFQ and quote side by side,
and who submitted and approved the allocation. Unknown values are null; nothing is ranked or invented.
Scope: SOW step 4, BRD S4-D01, S4-W05, S4-W07, S4-A05, S4-F01..S4-F10, S4-M04;
       defaults Q-S4-A05-1, Q-S4-A06-2, Q-S4-M04-1
"""

from apps.core.roles import Area, can_view
from apps.financing.closed import closed_state, newest_closed
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.records import live_request
from apps.financing.terms import shown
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
# Readers that mean the quote came from a scanned file.
SCANNED_READERS = frozenset({"document_intelligence"})


# Quote values only financing viewers see (default Q-S6-A06-1).
COST_KEYS = ("fundingCode", "confPct", "marginPct", "refRate")
# Rows joined to each bank line for the screen.
LINE_JOINS = ("bank", "rfq_email", "quote__source_email", "quote__extraction")


def when(value) -> str | None:
    """Purpose:  A time as ISO text to the minute.
    Inputs:   value - a datetime or None.
    Output:   the text or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # Empty stays empty.
    return value.isoformat(timespec="minutes") if value else None


def number(value) -> float | None:
    """Purpose:  A stored decimal as a plain number for the screen.
    Inputs:   value - a Decimal or None.
    Output:   the number or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # Empty stays empty.
    return float(value) if value is not None else None


def source_of(quote: BankQuote) -> str:
    """Purpose:  Where a quote came from: the email body, an attachment, a scanned file, or by hand.
    Inputs:   quote - the quote with its reading joined.
    Output:   "email", "attachment", "scanned" or "hand".
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-3 (a quote typed by hand shows that it was)
    """
    # No reading: typed by Treasury.
    if quote.extraction is None:
        # By hand.
        return "hand"
    # Read from a file, or from the body.
    if quote.extraction.attachment_id is None and quote.extraction.reader in ("", "email_body"):
        # Email body.
        return "email"
    # Scanned files go through OCR.
    return "scanned" if quote.extraction.reader in SCANNED_READERS else "attachment"


def quote_view(line: BankAllocation) -> dict | None:
    """Purpose:  One bank's quote in the Quote shape, or None when the bank has none.
    Inputs:   line - the allocation line with its quote joined.
    Output:   the Quote dict or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W05, S4-A05; defaults Q-S4-A06-2 (quantity changed), Q-S4-F04-1
    """
    # The quote, if any.
    quote = getattr(line, "quote", None)
    # Not replied yet.
    if quote is None:
        # Shown empty for the bank.
        return None
    # Screen shape; empty values are null.
    return {
        "bank": str(line.bank_id),
        "source": source_of(quote),
        **mail_parts(quote),
        "fundingCode": blank(quote.funding_code),
        "confPct": number(quote.confirmation_cost_pct),
        "tenorDays": quote.tenor_days,
        "marginPct": number(quote.margin_pct),
        "refRate": blank(quote.reference_rate),
        "validUntil": shown(quote.valid_until),
        "remarks": blank(quote.remarks),
        "edits": quote.edits,
        "qtyChanged": quote.quoted_mt is not None and quote.quoted_mt != line.allocated_mt,
    }


def mail_parts(quote: BankQuote) -> dict:
    """Purpose:  The reply email of a quote and when it arrived (or when it was typed).
    Inputs:   quote - the quote with its email joined.
    Output:   {"mailId", "receivedAt"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A08
    """
    # The reply email, if any.
    email = quote.source_email
    # Typed quotes have no email.
    if email is None:
        # Time it was started.
        return {"mailId": None, "receivedAt": when(quote.created_at)}
    # Mail id as the mailbox screen names it.
    return {"mailId": f"in-{email.pk}", "receivedAt": when(email.received_at)}


def blank(text: str) -> str | None:
    """Purpose:  Empty text as null for the screen.
    Inputs:   text - stored text.
    Output:   the text, or None when empty.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4 (unknown values are null, never invented)
    """
    # Empty reads as null.
    return text or None


def rfq_state(line: BankAllocation) -> str:
    """Purpose:  The RFQ state of one bank: none, sent, failed or received.
    Inputs:   line - the allocation line with its RFQ email and quote joined.
    Output:   the state.
    Errors:   none.
    Security: OWASP A10 - a failed send is never shown as sent.
    Scope:    BRD S4-A03 (failed RFQ not shown as sent); default Q-S4-A04-3
    """
    # A reply arrived.
    if getattr(getattr(line, "quote", None), "source_email_id", None):
        # Received.
        return "received"
    # Never sent.
    if line.rfq_email is None:
        # None.
        return "none"
    # Sent, or failed in the mailbox.
    return "failed" if line.rfq_email.status == OutboundEmail.Status.FAILED else "sent"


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
    """Purpose:  The rfq, rfqSentAt and rfqMail maps of the Financing shape.
    Inputs:   lines - the active lines.
    Output:   {"rfq", "rfqSentAt", "rfqMail"}.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-3 (send date and reply state per bank)
    """
    # Bank id to RFQ email, for lines that have one.
    sent = rfq_emails(lines)
    # Three maps.
    return {
        "rfq": {str(line.bank_id): rfq_state(line) for line in lines},
        "rfqSentAt": {bank: sent_at(email) for bank, email in sent.items()},
        "rfqMail": {bank: f"out-{email.pk}" for bank, email in sent.items()},
    }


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
        "preparedBy": request.submitted_by.get_username() if request.submitted_by else None,
        "submittedAt": when(request.submitted_at),
        "approvedBy": request.approved_by.get_username() if request.approved_by else None,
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
    """Purpose:  Section "financing" of the trade screen; null when the trade has no request.
    Inputs:   trade - the trade; user - who asks.
    Output:   {"financing": Financing dict or None}: the live request, else the newest closed one,
              with closedReason and closedAt; costs are null for users without the financing view
              right.
    Errors:   none.
    Security: OWASP A01 - funding codes, confirmation cost, margin and reference rate only for
              financing viewers (default Q-S6-A06-1).
    Scope:    SOW step 4
    """
    # The live request, else the newest closed one.
    request = live_request(trade) or newest_closed(trade)
    # Nothing to show.
    if request is None:
        # Null section.
        return {"financing": None}
    # Screen shape.
    view = financing_view(trade, request)
    # Costs only for financing viewers.
    return {"financing": view if can_view(user, Area.FINANCING) else without_costs(view)}


def without_costs(view: dict) -> dict:
    """Purpose:  The financing shape with every quote's cost values set to null.
    Inputs:   view - the full Financing dict.
    Output:   a copy whose quotes hold no funding code, confirmation cost, margin or reference rate.
    Errors:   none.
    Security: OWASP A01 - default Q-S6-A06-1.
    Scope:    SOW step 4
    """
    # Each quote without its costs; banks that have not replied stay null.
    quotes = {bank: quote and quote | dict.fromkeys(COST_KEYS) for bank, quote in view["quotes"].items()}
    # Same shape.
    return view | {"quotes": quotes}
