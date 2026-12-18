"""Module: tests / made-up LC lines with their funding quotes.
Scope: tooling; decisions D31, D34
"""

from datetime import date

from django.utils import timezone

from apps.extraction.models import Extraction
from apps.financing.models import FundingQuote
from apps.financing.parts import new_part
from apps.financing.terms import terms_of
from apps.mailbox.models import DocumentKind, InboundEmail
from apps.plan.hooks import run_settled
from apps.plan.models import LCLine

# A quote that never ends during a test.
FAR = date(2999, 12, 31)


def add_line(trade, bank, qty=1000, **columns) -> LCLine:
    """Purpose:  An LC line of a trade at one bank, with LC date today and payment in 180 days.
    Inputs:   trade - or None for a free line; bank - or None; qty - MT; columns - other columns.
    Output:   the line.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Made-up defaults, the caller's values on top.
    values = {"lc_date": timezone.localdate(), "payment_kind": "usance", "payment_days": 180} | columns
    # The line.
    return LCLine.objects.create(trade=trade, bank=bank, quantity_mt=qty, **values)


def add_quote(line: LCLine, user=None, rate: str = "0.45%", **columns) -> FundingQuote:
    """Purpose:  The funding quote of a line, with the go-ahead of finance when a user is given.
    Inputs:   line; user - who releases it, or None; rate - of the confirmation; columns - other columns.
    Output:   the quote.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One part is enough.
    values = {"parts": {"conf": new_part("Confirm Bank", rate)}, "valid_until": FAR, "funding_code": "FC1"}
    # Who released it, when, and for which value.
    given = {"go_ahead_by": user, "go_ahead_at": timezone.now(), "go_ahead_terms": terms_of(line)}
    # The quote.
    return FundingQuote.objects.create(
        line=line, received_at=timezone.now(), **values | (given if user else {}) | columns
    )


def released_line(trade, bank, user, **columns) -> LCLine:
    """Purpose:  A line that finance released, with its LC draft.
    Inputs:   trade; bank; user - of finance; columns - qty and other columns of the line.
    Output:   the line.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Line and quote.
    line = add_line(trade, bank, **columns)
    # Released.
    add_quote(line, user)
    # Read again, so that the quote is known.
    line = LCLine.objects.get(pk=line.pk)
    # The draft comes by itself.
    run_settled(line, user)
    # The line.
    return line


def quote_email(sender: str, subject: str, text: str, **columns) -> Extraction:
    """Purpose:  A received quote email and its reading, with no fields read by the AI.
    Inputs:   sender; subject; text - the body; columns - other columns of the email.
    Output:   the reading.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Made-up email.
    values = {"graph_message_id": f"{sender} {subject}", "kind": DocumentKind.BANK_QUOTE} | columns
    # Stored as received and linked by the system.
    email = InboundEmail.objects.create(
        sender=sender, subject=subject, body_text=text, received_at=timezone.now(), status="linked", **values
    )
    # The reading.
    return Extraction.objects.create(email=email, kind=DocumentKind.BANK_QUOTE, reader="email_body")
