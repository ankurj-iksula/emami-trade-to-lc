"""Module: financing / the requests to banks for the trade screen.
Scope: decision D35; docs/api/LC_PLAN_API.md section 5
"""

from apps.core.values import iso_day, iso_minute, mail_ref
from apps.financing.ask_texts import bank_views, line_texts
from apps.financing.asks import is_on
from apps.financing.models import BankAsk
from apps.financing.parts import PARTS
from apps.plan.lines import is_locked
from apps.plan.models import LCLine
from apps.trades.models import Trade

# What a user without the right, or an installation that does not ask banks, gets.
NOTHING = {"on": False, "texts": {}, "banks": [], "asks": []}


def asks_view(trade: Trade, lines: list[LCLine]) -> dict:
    """Purpose:  The requests to banks for the trade screen.
    Inputs:   trade; lines - of the trade.
    Output:   {"on", "texts", "banks", "asks"}; only open requests of lines that the bank does not have.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Switched off.
    if not is_on():
        # Nothing to show.
        return NOTHING
    # Open lines.
    ids = [line.pk for line in lines if not is_locked(line)]
    # Their requests.
    asks = BankAsk.objects.filter(line__in=ids, closed=False).select_related("email")
    # Texts for a new request and the requests so far.
    return {
        "on": True,
        "texts": line_texts(lines),
        "banks": bank_views(trade),
        "asks": [ask_view(ask) for ask in asks],
    }


def reply_view(ask: BankAsk) -> dict | None:
    """Purpose:  The reply of a bank for the screen.
    Inputs:   ask.
    Output:   rates by part, last day, email and time; None before it came.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # No reply yet.
    if ask.reply_at is None:
        # Nothing.
        return None
    # Rates and the rest.
    return {key: ask.reply.get(key) for key in PARTS} | {
        "validUntil": iso_day(ask.reply_valid_until),
        "mailId": mail_ref("in", ask.reply_email_id),
        "at": iso_minute(ask.reply_at),
    }


def ask_view(ask: BankAsk) -> dict:
    """Purpose:  One request with its reply.
    Inputs:   ask.
    Output:   one entry of bankAsks.asks.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Its email.
    email = ask.email
    # For the screen.
    return {
        "id": str(ask.pk),
        "line": str(ask.line_id),
        "bank": str(ask.bank_id),
        "parts": ask.parts,
        "state": "replied" if ask.reply_at else getattr(email, "status", "queued"),
        "sentAt": iso_minute(getattr(email, "sent_at", None)),
        "failure": getattr(email, "failure_reason", "") or None,
        "reply": reply_view(ask),
    }
