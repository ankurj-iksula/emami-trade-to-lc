"""Module: financing / the funding quote on the screens.
Scope: decision D34; docs/api/LC_PLAN_API.md
"""

from django.utils import timezone

from apps.core.names import display_name
from apps.core.roles import Area, can_view
from apps.core.values import iso_minute, mail_ref
from apps.financing.ask_views import NOTHING, asks_view
from apps.financing.goahead import quote_of, ready, waiting_checks
from apps.financing.models import FundingQuote
from apps.financing.parts import PARTS, terms_of
from apps.financing.request import request_view
from apps.plan.lines import lines_of
from apps.plan.models import LCLine
from apps.trades.models import Trade


def part_view(part: dict | None, finance: bool) -> dict | None:
    """Purpose:  One part of a quote.
    Inputs:   part - as stored, or None; finance - the user may see rates.
    Output:   the Part shape.
    Errors:   none.
    Security: OWASP A01 - other users get the bank and no rate or condition.
    Scope:    decisions D34, D41, D43
    """
    # Not quoted.
    if part is None:
        # Nothing.
        return None
    # Rate and conditions for finance only.
    return part | ({"terms": terms_of(part["rate"])} if finance else {"rate": None, "terms": None})


def parts_view(quote: FundingQuote, finance: bool) -> dict:
    """Purpose:  The three parts of a quote.
    Inputs:   quote; finance - the user may see rates.
    Output:   Part by key.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # Each part.
    return {key: part_view(quote.parts.get(key), finance) for key in PARTS}


def dates_view(line: LCLine, quote: FundingQuote) -> dict:
    """Purpose:  The validity of a quote against today and the LC date.
    Inputs:   line - the line; quote - its quote.
    Output:   validUntil, expired and endsBeforeLcDate.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Last day.
    last = quote.valid_until
    # Flags only when the dates are known.
    return {
        "validUntil": last.isoformat() if last else None,
        "expired": bool(last and last < timezone.localdate()),
        "endsBeforeLcDate": bool(last and line.lc_date and last < line.lc_date),
    }


def go_ahead_view(quote: FundingQuote) -> dict | None:
    """Purpose:  Who gave the go-ahead, when and how.
    Inputs:   quote.
    Output:   {"by", "at", "byEmail"}, or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # Not given.
    if quote.go_ahead_at is None:
        # Nothing.
        return None
    # For the screen.
    return {
        "by": display_name(quote.go_ahead_by),
        "at": quote.go_ahead_at.isoformat(timespec="minutes"),
        "byEmail": quote.go_ahead_by_email,
    }


def private_part(quote: FundingQuote, finance: bool) -> dict:
    """Purpose:  Funding code, emails and cost statement of a quote.
    Inputs:   quote; finance - whether the reader may see bank terms.
    Output:   the values; all None without the right.
    Errors:   none.
    Security: OWASP A01 - default Q-S6-A06-1.
    Scope:    decision D34
    """
    # Code and ids.
    values = {
        "fundingCode": quote.funding_code or None,
        "mailId": mail_ref("in", quote.source_email_id),
        "newerMailId": mail_ref("in", quote.newer_email_id),
        "costStatement": mail_ref("att", quote.cost_statement_id),
    }
    # Hidden from everyone else.
    return values if finance else dict.fromkeys(values)


def quote_part(line: LCLine, page) -> dict:
    """Purpose:  Hook: the quote of a line for the Line shape.
    Inputs:   line - the line; page - plan.shapes.Page: who asks and the settings every line needs.
    Output:   {"quote": the quote or None}.
    Errors:   none.
    Security: OWASP A01 - rates, funding code and cost statement only with the financing right.
    Scope:    decision D34
    """
    # The quote.
    quote, finance = quote_of(line), can_view(page.user, Area.FINANCING)
    # None yet.
    if quote is None:
        # Empty.
        return {"quote": None}
    # Where it came from and what is open.
    view = {
        "source": quote.source,
        "receivedAt": iso_minute(quote.received_at),
        "by": display_name(quote.entered_by),
        "toCheck": waiting_checks(quote, page.high),
        "doubts": quote.doubts,
        "goAhead": go_ahead_view(quote),
    }
    # With its parts, dates and what only finance sees.
    return {
        "quote": view | parts_view(quote, finance) | dates_view(line, quote) | private_part(quote, finance)
    }


def financing_section(trade: Trade, user) -> dict:
    """Purpose:  Section of the trade screen: financing.
    Inputs:   trade; user - who asks.
    Output:   readiness of Step 4 and the quote requests.
    Errors:   none.
    Security: OWASP A01 - requests only for users with the financing view right.
    Scope:    decisions D34, D41, D43
    """
    # Reasons and right.
    reasons, finance = ready(trade), can_view(user, Area.FINANCING)
    # Lines for the requests.
    lines = lines_of(trade) if finance else []
    # For the screen.
    return {
        "financing": {"ready": not reasons, "reasons": reasons},
        "quoteRequest": request_view(trade, lines) if finance else None,
        "bankAsks": asks_view(trade, lines) if finance else NOTHING,
    }
