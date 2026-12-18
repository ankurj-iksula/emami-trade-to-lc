"""Module: financing / bank allocation.
Treasury adds banks from the Bank Master and splits the contract quantity across them. The checks of
the split are in split_checks.py.
Scope: SOW step 4, BRD S4-W02, S4-W06, S4-F01, S4-F02, S4-F09, S4-A02, S4-A06;
       defaults Q9, Q-S4-F03-1, Q-S4-F08-1 in docs/OPEN_QUESTIONS.md
"""

import re
from decimal import Decimal

from apps.core.errors import NotFound, ValidationFailed
from apps.financing.models import BankAllocation, FinancingRequest
from apps.financing.records import open_request
from apps.masters.models import Bank
from apps.trades.models import Trade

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
    request, bank = open_request(trade, body), bank_of(body)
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
    request, bank = open_request(trade, body), bank_of(body)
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
    request, bank, qty = open_request(trade, body), bank_of(body), qty_of(body)
    # The bank's line; a bank not yet on the allocation is added.
    line = line_of(request, bank)
    # New quantity.
    line.allocated_mt = qty
    # Save one column.
    line.save(update_fields=["allocated_mt", "updated_at"])
    # Audit sentence.
    return f"Set {bank.name} to {mt(qty)} MT"
