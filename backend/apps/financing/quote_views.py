"""Module: financing / one bank's quote on the screen.
Builds the Quote shape: the terms, where they came from, Treasury's edits, and whether the bank's
quantity changed since the bank quoted. Cost values are removed for users who may not view the financing
area. Unknown values are null.
Scope: SOW step 4, BRD S4-W05, S4-A05, S4-F03..S4-F08, S6-A06, P-M21;
       defaults Q-S4-A06-2, Q-S6-A06-1, Q-P-M21-1
"""

from apps.financing.models import BankAllocation, BankQuote
from apps.financing.terms import shown

# Readers that mean the quote came from a scanned file.
SCANNED_READERS = frozenset({"document_intelligence"})
# Quote values only financing viewers see (default Q-S6-A06-1).
COST_KEYS = ("fundingCode", "confPct", "marginPct", "refRate", "chargeText", "chargeUsd", "remarks")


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
        "currency": blank(quote.currency),
        "chargeText": blank(quote.charge_text),
        "chargeUsd": number(quote.charge_usd),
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


def without_costs(view: dict) -> dict:
    """Purpose:  The financing shape with every quote's cost values and cost statement set to null.
    Inputs:   view - the full Financing dict.
    Output:   a copy whose quotes hold no cost value, now or in their edit history.
    Errors:   none.
    Security: OWASP A01 - default Q-S6-A06-1.
    Scope:    SOW step 4
    """
    # Each quote without its costs; banks that have not replied stay null.
    quotes = {bank: quote and quote_without_costs(quote) for bank, quote in view["quotes"].items()}
    # Same shape.
    return view | {"quotes": quotes, "costStatement": dict.fromkeys(quotes)}


def quote_without_costs(quote: dict) -> dict:
    """Purpose:  One quote with its cost values and their earlier values set to null.
    Inputs:   quote - the Quote dict.
    Output:   a copy that still shows who edited a cost value and when.
    Errors:   none.
    Security: OWASP A01 - default Q-S6-A06-1.
    Scope:    SOW step 4
    """
    # The value before an edit is as private as the value now.
    edits = {key: edit | {"from": None} if key in COST_KEYS else edit for key, edit in quote["edits"].items()}
    # Same shape.
    return quote | dict.fromkeys(COST_KEYS) | {"edits": edits}
