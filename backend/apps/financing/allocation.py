"""Module: financing / bank allocation.
Treasury adds banks from the Bank Master, splits the contract quantity across them, and the split is
checked against the contract band and the quotes. The checks live in one function (split_open) that
submission and approval both use.
Scope: SOW step 4, BRD S4-W02, S4-W06, S4-F01, S4-F02, S4-F09, S4-A02, S4-A06;
       defaults Q9, Q-S4-F03-1, Q-S4-F08-1 in docs/OPEN_QUESTIONS.md
"""

import re
from decimal import Decimal

from django.utils import timezone

from apps.core.errors import NotFound, ValidationFailed
from apps.extraction import review
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.records import allocated_total, open_request
from apps.masters.models import Bank
from apps.trades.models import Trade
from apps.trades.values import first_number

# A bank id as the screen sends it: digits only.
BANK_ID = re.compile(r"\d{1,9}")
# Largest quantity accepted for one bank line, in MT.
MAX_MT = 10_000_000


def mt(value) -> str:
    """Purpose:  Show a quantity in MT with thousands separators and no trailing zeros.
    Inputs:   value - a number.
    Output:   for example "5,000" or "1,250.5".
    Errors:   none.
    Security: none.
    Scope:    SOW step 4 (messages)
    """
    # Normalised decimal, fixed notation.
    return f"{Decimal(value).normalize():,f}"


def bank_of(body: dict) -> Bank:
    """Purpose:  The active Bank Master row a command names.
    Inputs:   body - command body with "bank" (the bank id as text).
    Output:   the bank.
    Errors:   ValidationFailed when the id is not a bank in the Bank Master or the bank is inactive.
    Security: OWASP A03 - digits only; no free-text bank.
    Scope:    BRD S4-F01 (banks from the Bank Master only)
    """
    # Id as text.
    text = str(body.get("bank", ""))
    # Active bank with that id.
    bank = Bank.objects.filter(pk=int(text), is_active=True).first() if BANK_ID.fullmatch(text) else None
    # Unknown or inactive.
    if bank is None:
        # Plain message.
        raise ValidationFailed(code="BANK_INVALID", message="Choose an active bank from the Bank Master.")
    # The bank.
    return bank


def qty_of(body: dict) -> Decimal:
    """Purpose:  Read and check the quantity of a setAllocation command.
    Inputs:   body - command body with "qty".
    Output:   the quantity in MT.
    Errors:   ValidationFailed when it is not a whole number from 0 to the limit.
    Security: OWASP A03 - type and range checked.
    Scope:    BRD S4-F02
    """
    # Value as sent.
    value = body.get("qty")
    # A real whole number (a boolean is not a quantity).
    whole = isinstance(value, int | float) and not isinstance(value, bool) and float(value).is_integer()
    # Whole and in range.
    if not whole or not 0 <= value <= MAX_MT:
        # Plain message.
        raise ValidationFailed(code="QTY_INVALID", message="Enter the quantity as a whole number of MT.")
    # Stored as a decimal.
    return Decimal(int(value))


def line_of(request: FinancingRequest, bank: Bank) -> BankAllocation:
    """Purpose:  The request's line for a bank, made or put back on the allocation if needed.
    Inputs:   request - the open request; bank - an active bank.
    Output:   the active line.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F01
    """
    # Existing line, or a new one with no quantity.
    line, _ = BankAllocation.objects.get_or_create(request=request, bank=bank, defaults={"allocated_mt": 0})
    # A removed bank comes back with its history.
    if not line.active:
        # Back on the allocation.
        line.active = True
        # Save one column.
        line.save(update_fields=["active", "updated_at"])
    # The line.
    return line


def add_bank(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command addAllocationBank: put a Bank Master bank on the allocation.
    Inputs:   trade; body {"bank"}; _user - unused (the engine audits the change).
    Output:   audit sentence.
    Errors:   InvalidTransition when locked or Step 4 is closed; NotFound; ValidationFailed.
    Security: OWASP A03 - banks from the Bank Master only.
    Scope:    BRD S4-F01, S4-A08
    """
    # Open request and checked bank.
    request, bank = open_request(trade), bank_of(body)
    # Line made or put back.
    line_of(request, bank)
    # Audit sentence.
    return f"Added {bank.name} to the allocation"


def remove_bank(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command removeAllocationBank: take a bank off the allocation, keeping its record.
    Inputs:   trade; body {"bank"}; _user - unused.
    Output:   audit sentence.
    Errors:   InvalidTransition when locked or Step 4 is closed; NotFound when the bank is not on it.
    Security: none (nothing is deleted; the RFQ and quote stay for the record).
    Scope:    BRD S4-A06, S4-A08
    """
    # Open request and checked bank.
    request, bank = open_request(trade), bank_of(body)
    # Active line of that bank.
    changed = BankAllocation.objects.filter(request=request, bank=bank, active=True).update(active=False)
    # Not on the allocation.
    if not changed:
        # Plain message.
        raise NotFound(code="ALLOCATION_BANK_NOT_FOUND", message="This bank is not on the allocation.")
    # Audit sentence.
    return f"Removed {bank.name} from the allocation"


def set_allocation(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command setAllocation: set the quantity in MT for one bank.
    Inputs:   trade; body {"bank", "qty"}; _user - unused (the engine audits the change).
    Output:   audit sentence.
    Errors:   InvalidTransition when locked or Step 4 is closed; NotFound; ValidationFailed.
    Security: OWASP A01 role checked by the engine; A03 values checked.
    Scope:    BRD S4-A02, S4-F01, S4-F02, S4-A08
    """
    # Open request, checked bank and quantity.
    request, bank, qty = open_request(trade), bank_of(body), qty_of(body)
    # The bank's line; a bank not yet on the allocation is added.
    line = line_of(request, bank)
    # New quantity.
    line.allocated_mt = qty
    # Save one column.
    line.save(update_fields=["allocated_mt", "updated_at"])
    # Audit sentence.
    return f"Set {bank.name} to {mt(qty)} MT"


def band(trade: Trade) -> tuple[Decimal, Decimal] | None:
    """Purpose:  The allowed split total: contract quantity plus or minus the contract tolerance.
    Inputs:   trade - the trade.
    Output:   (lowest, highest) in MT, or None when the contract quantity is not known.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F02, S4-F09; default Q9 (tolerance in percent; no tolerance means exact)
    """
    # Unknown quantity: nothing to check against.
    if trade.quantity_mt is None:
        # Not known.
        return None
    # Tolerance percent as written, for example "+/- 2%".
    part = trade.quantity_mt * (first_number(trade.tolerance) or 0) / 100
    # Both ends.
    return trade.quantity_mt - part, trade.quantity_mt + part


def split_reasons(trade: Trade, request: FinancingRequest) -> list[str]:
    """Purpose:  Say why the split total cannot be approved, if it cannot.
    Inputs:   trade - the trade; request - its request.
    Output:   reasons; empty when the total is inside the band.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W02, S4-A02, S4-A06; default Q9
    """
    # Allowed range.
    limits = band(trade)
    # No quantity on the trade.
    if limits is None:
        # Plain reason.
        return ["The contract quantity is not known, so the bank split cannot be checked."]
    # Current total.
    total = allocated_total(request)
    # Inside the band.
    if limits[0] <= total <= limits[1]:
        # Nothing to say.
        return []
    # Plain reason with the numbers.
    return [
        f"The bank split totals {mt(total)} MT. It must be between {mt(limits[0])} and {mt(limits[1])} MT."
    ]


def quote_of(line: BankAllocation) -> BankQuote | None:
    """Purpose:  The quote of an allocation line, if one arrived or was typed.
    Inputs:   line - the allocation line.
    Output:   the quote or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # A missing reverse one-to-one reads as None.
    return getattr(line, "quote", None)


def is_expired(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether a quote's validity date has passed.
    Inputs:   quote - the quote or None.
    Output:   True when the quote has a validity date before today.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F08; default Q-S4-F08-1
    """
    # Only a dated quote can expire.
    return bool(quote and quote.valid_until and quote.valid_until < timezone.localdate())


def validity_unread(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether the bank's reply states a validity that could not be read as a date.
    Inputs:   quote - the quote or None.
    Output:   True when the quote has no validity date but the reply it was read from has validity text.
    Errors:   none.
    Security: OWASP A04 - an unreadable validity is never taken as "no expiry".
    Scope:    BRD S4-W04, S4-F08; default Q-S4-F08-1
    """
    # A dated quote, a quote typed by hand or no quote: nothing unread.
    if quote is None or quote.valid_until or quote.extraction_id is None:
        # Nothing to flag.
        return False
    # Validity text as read from the reply (edited value wins); the stored date stays empty when unreadable.
    return bool(review.values_of(quote.extraction).get("valid_until", "").strip())


def banks_where(lines, test) -> list[str]:
    """Purpose:  The names of the banks whose line's quote passes a test.
    Inputs:   lines - allocation lines with bank and quote joined; test - function(quote or None).
    Output:   bank names in line order.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # One pass.
    return [line.bank.name for line in lines if test(quote_of(line))]


def quote_reasons(request: FinancingRequest) -> list[str]:
    """Purpose:  Say which bank lines cannot be approved because of their quote.
    Inputs:   request - the request.
    Output:   reasons; empty when every line with a quantity has a valid quote with a funding code.
    Errors:   none.
    Security: OWASP A04 - an expired quote, an unreadable validity or a line without a funding code is
              never approved.
    Scope:    BRD S4-W06; defaults Q-S4-F03-1 (funding code needed), Q-S4-F08-1 (no expired quote)
    """
    # Lines with a quantity, with bank and quote.
    lines = BankAllocation.objects.filter(request=request, active=True, allocated_mt__gt=0).select_related(
        "bank", "quote"
    )
    # Banks with no funding code yet.
    no_code = banks_where(lines, lambda quote: not getattr(quote, "funding_code", ""))
    # Banks whose quote has expired.
    late = banks_where(lines, is_expired)
    # Plain reasons.
    reasons = [f"No funding code yet from: {', '.join(no_code)}."] if no_code else []
    # Expired quotes need a new quote or an extension first.
    reasons += [f"Quote validity has passed for: {', '.join(late)}. Get a new quote first."] if late else []
    # A validity the bank wrote that could not be read is not taken as valid.
    return reasons + [
        f"The validity date of {name}'s quote could not be read. Enter it by hand."
        for name in banks_where(lines, validity_unread)
    ]


def split_open(trade: Trade, request: FinancingRequest | None) -> list[str]:
    """Purpose:  Reasons the allocation cannot be submitted or approved yet.
    Inputs:   trade - the trade; request - its live request, or None.
    Output:   reasons; empty when the split and the quotes are in order.
    Errors:   none.
    Security: OWASP A04 - the same check on submission and on approval.
    Scope:    BRD S4-W06, S4-A06; defaults Q9, Q-S4-F03-1, Q-S4-F08-1
    """
    # Nothing to check.
    if request is None:
        # Plain reason.
        return ["There is no financing request for this trade."]
    # Split, then quotes.
    return split_reasons(trade, request) + quote_reasons(request)
