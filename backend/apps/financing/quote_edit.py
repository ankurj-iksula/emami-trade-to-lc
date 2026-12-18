"""Module: financing / Treasury edits to a quote.
Every quote value is a proposal Treasury confirms or edits. An edit keeps the value as read, the user
and the time; on a bank with no quote, the first value starts a quote typed by hand.
Scope: SOW step 4, BRD S4-D03, S4-D04, S4-A05, S4-A06, S4-A08;
       defaults Q-S4-A04-2, Q-S4-A04-3, Q-S4-F04-1, Q-S4-F07-1, Q17 in docs/OPEN_QUESTIONS.md
"""

from django.utils import timezone

from apps.core.audit import Change
from apps.core.errors import NotFound
from apps.core.names import display_name
from apps.financing.allocation import bank_of
from apps.financing.models import BankAllocation, BankQuote
from apps.financing.records import open_request, refresh_status
from apps.financing.terms import from_screen, shown
from apps.trades.models import Trade

# Plain names of the quote values for the audit trail.
LABELS = {
    "fundingCode": "funding code",
    "confPct": "confirmation cost",
    "tenorDays": "tenor",
    "marginPct": "margin",
    "refRate": "reference rate",
    "validUntil": "validity date",
    "remarks": "remarks",
    "currency": "quote currency",
    "chargeUsd": "charge in USD",
}
# A note is not a new quote; every other typed value is a quote for the quantity now (Q-S4-A06-2).
NOTES = frozenset({"remarks"})


def quote_line(trade: Trade, body: dict) -> BankAllocation:
    """Purpose:  The open allocation line an editQuote command is about.
    Inputs:   trade - the trade; body - command body with "bank".
    Output:   the active line of that bank.
    Errors:   InvalidTransition when locked or Step 4 is closed; NotFound; ValidationFailed.
    Security: OWASP A04 - no quote edits after submission.
    Scope:    BRD S4-A06
    """
    # Open request and checked bank.
    request, bank = open_request(trade, body), bank_of(body)
    # The bank's active line.
    line = (
        BankAllocation.objects.filter(request=request, bank=bank, active=True).select_related("bank").first()
    )
    # Not on the allocation.
    if line is None:
        # Plain message.
        raise NotFound(code="ALLOCATION_BANK_NOT_FOUND", message="This bank is not on the allocation.")
    # The line.
    return line


def note_edit(quote: BankQuote, key: str, old, user) -> None:
    """Purpose:  Keep the value as first read, the user and the time of an edit on the quote.
    Inputs:   quote - the quote; key - screen key; old - the value before the edit; user - who edits.
    Output:   none (the quote is saved by the caller).
    Errors:   none.
    Security: OWASP A09 - the edit is kept apart from the extraction.
    Scope:    BRD S4-A06, S4-A08
    """
    # The first "from" stays: it is the value as read.
    first = quote.edits.get(key, {}).get("from", shown(old))
    # Who and when.
    quote.edits[key] = {"from": first, "by": display_name(user), "at": timezone.now().isoformat()}


def for_quantity_now(quote: BankQuote, key: str) -> None:
    """Purpose:  Clear "quantity changed" when Treasury retypes a quote value.
    Inputs:   quote - the quote; key - the value typed, also when it stays the same.
    Output:   none; the quote's quantity is saved.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A06; default Q-S4-A06-2
    """
    # A remark changes nothing.
    if key not in NOTES:
        # The bank line's quantity as it is now.
        quote.quoted_mt = quote.allocation.allocated_mt
        # Only this column.
        quote.save(update_fields=["quoted_mt", "updated_at"])


def edit_quote(trade: Trade, body: dict, user) -> str | Change:
    """Purpose:  Command editQuote: confirm, edit or clear one quote value; start a hand quote if none.
    Inputs:   trade; body {"bank", "key" (QuoteKey), "value" (text or null)}; user - who edits.
    Output:   audit sentence.
    Errors:   InvalidTransition; NotFound; ValidationFailed for an unknown key or unreadable value.
    Security: OWASP A03 known keys and checked values; A01 bank terms stay out of the open history.
    Scope:    BRD S4-A06; defaults Q-S4-A04-2, Q-S4-A04-3 (typed by hand)
    """
    # Line and checked value.
    line, key = quote_line(trade, body), str(body["key"])
    # Column and value to store.
    column, value = from_screen(key, body["value"])
    # Existing quote, or one typed by hand.
    quote, _ = BankQuote.objects.get_or_create(allocation=line, defaults={"quoted_mt": line.allocated_mt})
    # A retyped quote is for the quantity now.
    for_quantity_now(quote, key)
    # Value before.
    old = getattr(quote, column)
    # The same value again is a confirmation, not an edit.
    if shown(old) == shown(value):
        # Audit sentence only.
        return f"Confirmed the {LABELS[key]} of {line.bank.name}'s quote"
    # Edit history, then the value.
    note_edit(quote, key, old, user)
    # New value.
    setattr(quote, column, value)
    # Save.
    quote.save()
    # Request status follows.
    refresh_status(line.request)
    # The trade's history is open to every role, so the sentence leaves the bank's terms out.
    note = f"Set the {LABELS[key]} of {line.bank.name}'s quote"
    # Values for the audit log only.
    return Change(note, f"Quote: {LABELS[key]}", shown(old) or "", shown(value) or "")
